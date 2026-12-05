"""Select registered gates on the frozen development weeks and lock all years."""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix

from gates import compute_gates, parameter_grid


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "er_curve"))
sys.path.append(str(HERE.parent / "er_safe"))

from audit import direct_loss
from common import STATES, digest, forest_predict, hashed, js
from core import routing_matrix
from mixture import score_curves


PROTOCOL = json.loads((HERE / "protocol.json").read_text())
YEARS = tuple(PROTOCOL["years"])
EXPECTED_DEVELOPMENT = {2023: 28, 2024: 29, 2025: 24}
H = 0.25
LINEAR = "linear"
RECENT = "recent"
TARGETS = {LINEAR: "T", RECENT: "T_recent"}
HISTORICAL = {
    "F_HistoricalER": "Protected_ER_increment",
    "F_HistoricalLinear": "Protected_linear_increment",
    "Pooled_reference": "Pooled_AJ",
}
REPORT_METHODS = (
    "B_Base", "B_Global_h025", "C_Count_h025", "D_Pooled", "D_Strict", "E_ER", "E_Cautious",
    "D_Strong", "E_Strong", "Strict_at_E", "ER_at_Strict", "Strict_at_EStrong",
    "Canonical_ER", "Canonical_Strict", "OldObj_DStrong", "OldObj_EStrong",
    "Canonical_Old_ER", "Canonical_Old_Strict", "Step_DStrong", "Step_EStrong",
    "Binary_DStrong", "Binary_EStrong", "Recent_D_Strong", "Recent_E_Strong",
    "Recent_Global_h025", "Recent_Count_h025", "Recent_Canonical_ER", "Recent_Canonical_Strict",
    *HISTORICAL,
)
ORDINARY = ("pooled", "strict")
EVIDENCE = ("er", "cautious")
FAMILIES = (*ORDINARY, *EVIDENCE)
GRID = parameter_grid()
FOLDS = 5
LOSS_TIE = 1e-12
CACHE_FILES = (
    "private/development.npz", "private/leaf_panel_gains.parquet",
    "private/leaf_company_gains.parquet", "audit/data_adapter.json",
)
LOCK_ARCHIVES = ("model", "bootstrap_choices", "bootstrap_method_names")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _stamp():
    return datetime.now(timezone.utc).isoformat()


def _load_json(path):
    return json.loads(path.read_text())


def _array_hash(value):
    return hashlib.sha256(np.ascontiguousarray(value).view(np.uint8)).hexdigest()


def _read_registration(root):
    protocol_path = HERE / "protocol.json"
    registry_path = HERE / "experiment_registry.json"
    registered_path = root / "audit/registered_protocol.json"
    freeze_path = root / "audit/development_source_freeze.json"
    registered = _load_json(registered_path)
    protocol_hash = digest(protocol_path)
    registry_hash = digest(registry_path)
    _require(
        registered["protocol"] == _load_json(protocol_path) == PROTOCOL
        and registered["protocol_sha256"] == protocol_hash
        and registered["registry"] == _load_json(registry_path)
        and registered.get("registry_sha256", registry_hash) == registry_hash,
        "The registered protocol or experiment registry changed.",
    )
    freeze = _load_json(freeze_path)
    covered = set()
    for item in freeze["files"]:
        path = HERE / item["path"]
        if not path.is_file():
            path = REPO / item["path"]
        path = path.resolve()
        _require(
            path.is_relative_to(REPO) and path.is_file() and digest(path) == item["sha256"],
            f"A frozen development source differs from its recorded hash: {item['path']}",
        )
        covered.add(path)
    _require(
        {HERE / name for name in ("select_gates.py", "gates.py", "protocol.json", "experiment_registry.json")}
        <= covered,
        "The source freeze does not cover the selector, gate operators, protocol and registry.",
    )
    return dict(protocol_sha256=protocol_hash, registry_sha256=registry_hash,
                registered_protocol_sha256=digest(registered_path),
                development_source_freeze_sha256=digest(freeze_path))


@dataclass(frozen=True)
class Candidate:
    identifier: str
    direction: str
    policy: str
    family: str
    step: float
    evidence_step: float
    param: dict
    gate: np.ndarray
    historical_key: str = ""


class CandidateBank:
    def __init__(self, base, targets, panel):
        self.base = base
        self.delta = {name: curve - base for name, curve in targets.items()}
        self.same = {name: np.equal(curve, base).all(axis=(1, 2)) for name, curve in targets.items()}
        self.direction_hash = {name: _array_hash(delta) for name, delta in self.delta.items()}
        self.panel = panel
        self.candidates = []
        self.alpha_hashes = []
        self.prediction_keys = []
        self.mean_alpha = []
        self.pools = {}

    def add(self, candidate):
        gate = candidate.gate
        _require(
            gate.shape == (len(self.base),) and np.isfinite(gate).all()
            and (gate >= 0).all() and (gate <= 1).all(),
            f"Invalid gate for {candidate.identifier}.",
        )
        alpha = candidate.step * gate
        if candidate.historical_key:
            prediction_key = ("historical", candidate.historical_key)
        else:
            effective = np.where(self.same[candidate.direction], 0, alpha)
            prediction_key = (
                (self.direction_hash[candidate.direction], _array_hash(effective))
                if effective.any() else ("base", "")
            )
        self.candidates.append(candidate)
        self.alpha_hashes.append(_array_hash(alpha))
        self.prediction_keys.append(prediction_key)
        self.mean_alpha.append(float(alpha.mean()))
        return len(self.candidates) - 1

    def fitted(self, direction, policy, step, evidence_step, param, families):
        mean, std, n, *_ = self.panel[direction, evidence_step]
        er, strict, pooled, diag = compute_gates(mean, std, n, evidence_step, param, self.same[direction])
        attenuation = 1 - diag["conditional_conflict"]
        gates = dict(er=er, strict=strict, pooled=pooled, cautious=er * attenuation,
                     strict_cautious=strict * attenuation)
        result = {}
        for name in families:
            values = gates[name]
            if policy == "binary":
                values = (values > 0.5).astype(float)
            identifier = f"{direction}_{policy}_h{step:g}_g{evidence_step:g}_{name}_{param['id']}"
            result[name] = self.add(Candidate(identifier, direction, policy, name, step,
                                              evidence_step, param, values))
        return result

    def curve(self, index, cache):
        candidate = self.candidates[index]
        if candidate.historical_key:
            return cache[candidate.historical_key]
        alpha = candidate.step * candidate.gate
        return self.base + alpha[:, None, None] * self.delta[candidate.direction]

    def ledger_record(self, index):
        candidate = self.candidates[index]
        return dict(
            candidate_index=index, candidate_id=candidate.identifier, direction=candidate.direction,
            policy=candidate.policy, family=candidate.family, h_execute=candidate.step,
            evidence_h=candidate.evidence_step, param_id=candidate.param.get("id", ""),
            c=candidate.param.get("c"), temp=candidate.param.get("temp"),
            deadzone=candidate.param.get("deadzone"),
            disagreement_penalty=candidate.param.get("disagreement_penalty"),
            explicit_no_update=bool(candidate.param.get("disabled", False)),
            mean_leaf_alpha=self.mean_alpha[index],
            nonzero_gates=int(np.count_nonzero(candidate.gate)),
            alpha_sha256=self.alpha_hashes[index],
        )


def _load_cache(root, year):
    cache = root / f"cache/year_{year}"
    hashes = {name: digest(cache / name) for name in CACHE_FILES}
    audit = _load_json(cache / "audit/data_adapter.json")
    _require(
        audit["status"] == "passed" and audit["year"] == year
        and audit["old_certify_role_used_for_new_development"]
        and audit["old_certify_retroactively_viewed"]
        and audit["old_oof_held_excluded_from_fixed_fold_forests"]
        and audit["panel_counts_match_old_r_independent_raw_oob_counts"]
        and not audit["old_oof_train_scores_used_for_new_validation"]
        and not audit["test_labels_opened"] and audit["forests_trained"] == 0
        and audit["inputs_unchanged"],
        f"The frozen development cache for {year} lacks the required lineage audit.",
    )
    with np.load(cache / "private/development.npz", allow_pickle=False) as archive:
        dev = {key: archive[key] for key in (
            "B", *TARGETS.values(), *HISTORICAL.values(), "codes", "routes",
            "edges", "horizon", "time", "event",
        )}
    base, edges, routes, codes = (dev[key] for key in ("B", "edges", "routes", "codes"))
    horizon, time, event = (dev[key] for key in ("horizon", "time", "event"))
    _require(
        len(edges) >= 1 and np.array_equal(edges, np.arange(30, 30 * (len(edges) + 1), 30))
        and base.shape == (audit["leaf_count"], len(edges), 3)
        and routes.shape == (len(codes), 96) and np.issubdtype(routes.dtype, np.integer)
        and (routes >= 0).all() and (routes < len(base)).all()
        and codes.ndim == 1 and codes.dtype.kind == "U" and (codes != "").all()
        and len(codes) == audit["development_weeks"]
        and len(np.unique(codes)) == audit["development_companies"] == EXPECTED_DEVELOPMENT[year]
        and horizon.shape == time.shape == event.shape == codes.shape
        and np.isfinite(horizon).all() and np.isfinite(time).all()
        and ((horizon > 0) & (horizon <= edges[-1])).all()
        and (time >= 0).all() and np.isin(event, (0, 1, 2)).all()
        and not np.any((event == 0) & (time < horizon - 1e-8)),
        f"The cached development grid, routes, companies or outcome support are invalid for {year}.",
    )
    for name in ("B", *TARGETS.values(), *HISTORICAL.values()):
        curve = dev[name]
        tol = PROTOCOL["probability_tolerance"]
        _require(
            curve.shape == base.shape and np.isfinite(curve).all()
            and curve.min() >= -tol and curve.max() <= 1 + tol
            and np.abs(curve.sum(axis=2) - 1).max() < tol
            and np.diff(curve[..., 1:], axis=1).min(initial=0.0) >= -tol
            and np.diff(curve[..., 0], axis=1).max(initial=0.0) <= tol
            and np.array_equal(curve[..., 1], base[..., 1]),
            f"The cached curve {name} is invalid or changes protected delisting.",
        )
    company = pd.read_parquet(cache / "private/leaf_company_gains.parquet", columns=["code", "panel"])
    _require(
        np.isin(company.panel, (0, 1)).all()
        and set(company.code).isdisjoint(codes)
        and company.groupby("code").panel.nunique().le(1).all(),
        "A company appears in development and evidence or in two evidence panels.",
    )
    panel = pd.read_parquet(cache / "private/leaf_panel_gains.parquet", columns=[
        "leaf", "panel", "direction", "h", "n_present", "n_scorable", "n_action",
        "mean_joint", "std_joint",
    ])
    _require(
        len(panel) == len(TARGETS) * len(PROTOCOL["h_values"]) * len(base) * 2
        and not panel.duplicated(["direction", "h", "leaf", "panel"]).any()
        and ((panel.n_action >= 0) & (panel.n_action <= panel.n_scorable)
             & (panel.n_scorable <= panel.n_present)).all(),
        "The panel support table is incomplete or has invalid company counts.",
    )
    result = {}
    for direction, target in TARGETS.items():
        same = np.equal(dev[target], base).all(axis=(1, 2))
        for step in PROTOCOL["h_values"]:
            part = panel[panel.direction.eq(direction) & panel.h.eq(step)].sort_values(["leaf", "panel"])
            _require(
                np.array_equal(part.leaf.to_numpy(), np.repeat(np.arange(len(base)), 2))
                and np.array_equal(part.panel.to_numpy(), np.tile((0, 1), len(base))),
                f"Misaligned panel summaries for {direction}, h={step}.",
            )
            values = tuple(part[name].to_numpy(float).reshape(-1, 2)
                           for name in ("mean_joint", "std_joint", "n_action", "n_present", "n_scorable"))
            _require(not values[2][same].any(), "Identical-action leaves have nonzero action evidence counts.")
            result[direction, step] = values
    return dev, result, hashes


def _registered_bank(dev, panel):
    base = dev["B"]
    bank = CandidateBank(base, {direction: dev[key] for direction, key in TARGETS.items()}, panel)
    fixed = {"B_Base": bank.add(Candidate("B_Base", LINEAR, "fixed", "base", 0.0, 0.0, {},
                                          np.zeros(len(base))))}
    treatments = [(LINEAR, "paired", h, h) for h in PROTOCOL["h_values"]] + [
        (LINEAR, "old_object", H, 1.0), (LINEAR, "binary", H, H), (RECENT, "paired", H, H),
    ]
    grid = {}
    for direction, policy, step, evidence_step in treatments:
        indices = {name: [] for name in FAMILIES}
        for param in GRID:
            additions = bank.fitted(direction, policy, step, evidence_step, param, FAMILIES)
            for name, index in additions.items():
                indices[name].append(index)
        grid[direction, policy, step] = indices
    primary = grid[LINEAR, "paired", H]
    for method, family in {"D_Pooled": "pooled", "D_Strict": "strict",
                           "E_ER": "er", "E_Cautious": "cautious"}.items():
        bank.pools[method] = primary[family]
    for suffix, families in (("DStrong", ORDINARY), ("EStrong", EVIDENCE)):
        side = suffix[0]
        bank.pools[f"{side}_Strong"] = [i for f in families for i in primary[f]]
        bank.pools[f"OldObj_{suffix}"] = [i for f in families for i in grid[LINEAR, "old_object", H][f]]
        bank.pools[f"Binary_{suffix}"] = [i for f in families for i in grid[LINEAR, "binary", H][f]]
        bank.pools[f"Recent_{side}_Strong"] = [i for f in families for i in grid[RECENT, "paired", H][f]]
        bank.pools[f"Step_{suffix}"] = [i for h in PROTOCOL["h_values"]
                                      for f in families for i in grid[LINEAR, "paired", h][f]]
    for direction, global_method, count_method in [
        (LINEAR, "B_Global_h025", "C_Count_h025"), (RECENT, "Recent_Global_h025", "Recent_Count_h025"),
    ]:
        n = panel[direction, H][2].sum(axis=1)
        fixed[global_method] = bank.add(Candidate(global_method, direction, "fixed", "global", H, H, {},
                                                  np.ones(len(base))))
        fixed[count_method] = bank.add(Candidate(count_method, direction, "fixed", "count", H, H,
                                                 {"c": 5}, n / (n + 5)))
    for prefix, direction, policy, evidence_step in [
        ("Canonical", LINEAR, "paired", H), ("Canonical_Old", LINEAR, "old_object", 1.0),
        ("Recent_Canonical", RECENT, "paired", H),
    ]:
        fitted = bank.fitted(direction, policy, H, evidence_step, PROTOCOL["canonical"], ("er", "strict"))
        fixed[f"{prefix}_ER"] = fitted["er"]
        fixed[f"{prefix}_Strict"] = fitted["strict"]
    for method, key in HISTORICAL.items():
        fixed[method] = bank.add(Candidate(method, "historical", "archived", "historical", 0.0, 0.0,
                                           {}, np.zeros(len(base)), key))
    _require(
        len(GRID) == 82 and len(grid) == 7
        and all(len(bank.pools[m]) == (656 if m.startswith("Step_") else 82 if m in {
            "D_Pooled", "D_Strict", "E_ER", "E_Cautious",
        } else 164) for m in bank.pools),
        "The candidate budgets differ from the registered grids.",
    )
    return bank, fixed


class DevelopmentScoring:
    def __init__(self, dev):
        self.dev = dev
        self.route = dev["routes"]
        base = dev["B"]
        self.w = routing_matrix(self.route, len(base))
        self.edges, self.horizon, self.time, self.event = (dev[key] for key in ("edges", "horizon", "time", "event"))
        self.codes, index, counts = np.unique(dev["codes"], return_inverse=True, return_counts=True)
        self.company_mean = csr_matrix(
            (1 / counts[index], (index, np.arange(len(index)))), shape=(len(counts), len(index))
        )
        prediction = forest_predict(base, self.route)
        self.base_score = self.company_mean @ self.weekly(prediction)
        stop = np.minimum(self.horizon[:, None], np.r_[self.edges[1:], self.edges[-1]])
        width = np.maximum(stop - self.edges, 0)
        pre_event = np.where(self.event > 0, np.minimum(self.time, self.horizon), self.horizon)
        before = np.clip(pre_event[:, None] - self.edges, 0, width)
        truth_r = (width - before) * (self.event == 2)[:, None]
        self.width = width / self.horizon[:, None]
        survival = 1 - prediction[..., 1:].sum(axis=2)
        self.survival_residual = (width * survival - before) / self.horizon[:, None]
        self.recovery_residual = (width * prediction[..., 2] - truth_r) / self.horizon[:, None]

    def weekly(self, prediction):
        return score_curves(prediction, self.edges, self.horizon, self.time, self.event)[0]

    def score_new(self, bank, indices, memo):
        """Integrate exact Brier changes after the fixed forest has averaged the action."""
        todo = {}
        for i in indices:
            key = bank.prediction_keys[i]
            if key not in memo:
                todo.setdefault(key, i)
        memo["base", ""] = self.base_score
        action_groups = {direction: [] for direction in TARGETS}
        for key, index in todo.items():
            candidate = bank.candidates[index]
            if candidate.historical_key:
                prediction = forest_predict(self.dev[candidate.historical_key], self.route)
                memo[key] = self.company_mean @ self.weekly(prediction)
            elif key != ("base", ""):
                action_groups[candidate.direction].append(index)
        for direction, group in action_groups.items():
            if group:
                self._score_actions(bank, direction, group, memo)
        return np.stack([memo[bank.prediction_keys[i]] for i in indices])

    def _score_actions(self, bank, direction, group, memo):
        # The action moves S and R oppositely, with D bitwise fixed. For each
        # week integrate d_R^2 plus twice the residual times the signed change.
        # Before the first edge all methods have [1, 0, 0], so it cancels here.
        delta = bank.delta[direction][..., 2]
        active = np.any(delta != 0, axis=1) & (self.w.getnnz(axis=0) > 0)
        if not active.any():
            for index in group:
                memo[bank.prediction_keys[index]] = self.base_score
            return
        routes = self.w[:, active]
        delta = delta[active]
        batch_size = 12
        for start in range(0, len(group), batch_size):
            indices = group[start : start + batch_size]
            entries = [bank.candidates[index] for index in indices]
            alpha = np.column_stack([c.step * c.gate[active] for c in entries])
            curve = (alpha[..., None] * delta[:, None, :]).reshape(len(delta), -1)
            change = (routes @ curve).reshape(len(self.route), len(entries), len(self.edges))
            square = np.einsum("wmh,wmh,wh->wm", change, change, self.width)
            s_change = square - 2 * np.einsum("wmh,wh->wm", change, self.survival_residual)
            r_change = square + 2 * np.einsum("wmh,wh->wm", change, self.recovery_residual)
            by_company_s = self.company_mean @ s_change
            by_company_r = self.company_mean @ r_change
            for col, index in enumerate(indices):
                score = self.base_score.copy()
                score[:, 0] += by_company_s[:, col]
                score[:, 2] += by_company_r[:, col]
                score[:, 3] = score[:, :3].sum(axis=1)
                memo[bank.prediction_keys[index]] = score

    def verify(self, bank, index, score):
        curves = bank.curve(index, self.dev)
        pred = forest_predict(curves, self.route)
        score_regression = float(np.abs(self.company_mean @ self.weekly(pred) - score).max())
        subset = np.unique(np.linspace(0, len(self.route) - 1, 23, dtype=int))
        direct = direct_loss(pred[subset], self.edges, self.horizon[subset], self.time[subset], self.event[subset])
        native = score_curves(pred[subset], self.edges, self.horizon[subset], self.time[subset],
                              self.event[subset])[0][:, :3]
        direct_error = float(np.abs(direct - native).max())
        _require(max(score_regression, direct_error) < PROTOCOL["score_tolerance"],
                 f"Incorrect complete-curve forest score for {bank.candidates[index].identifier}.")
        return score_regression, direct_error


def _choose(bank, pool, loss):
    finite = np.isfinite(loss)
    _require(finite.any(), "No valid development score in a registered gate pool.")
    best = np.min(loss[finite])
    contenders = np.asarray(pool)[finite & (loss <= best + LOSS_TIE)]
    return int(min(contenders, key=lambda i: (
        bank.mean_alpha[i], bank.candidates[i].identifier,
    )))


def _cross_validation(bank, scores, means, codes, year):
    folds = hashed(codes, PROTOCOL["gate_cv_key"], FOLDS)
    chosen, company_rows, summaries, fold_rows = {}, [], [], []
    for procedure, pool in bank.pools.items():
        chosen[procedure] = _choose(bank, pool, means[pool, 3])
        cv = np.full_like(scores[0], np.nan)
        for fold in range(FOLDS):
            held = folds == fold
            if not held.any():
                continue
            _require((~held).any(), "A gate CV fold contains all development companies.")
            fit_loss = scores[pool][:, ~held, 3].mean(axis=1)
            index = _choose(bank, pool, fit_loss)
            cv[held] = scores[index, held]
            fold_rows.append(dict(year=year, procedure=procedure, fold=fold,
                                  candidate_id=bank.candidates[index].identifier, companies_fit=int((~held).sum()),
                                  companies_held=int(held.sum()), fit_IBS=float(scores[index, ~held, 3].mean()),
                                  held_IBS=float(cv[held, 3].mean())))
            company_rows.extend(
                dict(year=year, procedure=procedure, code=code, fold=fold,
                     candidate_id=bank.candidates[index].identifier, **dict(zip(STATES, loss)))
                for code, loss in zip(codes[held], cv[held])
            )
        _require(np.isfinite(cv).all(), "A development company lacks a cross-validated gate score.")
        for j, state in enumerate(STATES):
            summaries.append(dict(year=year, procedure=procedure, state=state, cv_IBS=float(cv[:, j].mean()),
                                  selected_development_IBS=float(means[chosen[procedure], j]),
                                  companies=len(codes), nonempty_folds=len(np.unique(folds))))
    return chosen, summaries, company_rows, fold_rows


def company_poisson_weights(code, reps=PROTOCOL["bootstrap_reps"], seed=PROTOCOL["bootstrap_seed"]):
    key = int.from_bytes(hashlib.sha256(str(code).encode()).digest()[:8], "big")
    low, high = key & 0xFFFFFFFF, key >> 32
    return np.random.default_rng(np.random.SeedSequence([seed, low, high])).poisson(1, reps)


def _bootstrap(bank, codes, scores, methods):
    weights = np.column_stack([company_poisson_weights(code) for code in codes])
    total = weights.sum(axis=1)
    reps = len(weights)
    choices, names = {}, {}
    aliases = {}
    for method, (index, _) in methods.items():
        candidate = bank.candidates[index]
        if not candidate.historical_key:
            aliases.setdefault((candidate.direction, bank.alpha_hashes[index]), method)
    forms = {}
    for family in ("D", "E"):
        pool = bank.pools[f"{family}_Strong"]
        weighted = scores[pool, :, 3] @ weights.T
        np.divide(weighted, total, out=weighted, where=total > 0)
        indices = np.array([_choose(bank, pool, weighted[:, j]) for j in range(reps)], dtype=int)
        family_names = []
        for index in indices:
            candidate = bank.candidates[index]
            key = (candidate.direction, bank.alpha_hashes[index])
            if key not in aliases:
                method = f"Bootstrap_{index:05d}"
                methods[method] = (int(index), False)
                aliases[key] = method
            family_names.append(aliases[key])
        names[family] = np.asarray(family_names)
        choices[family] = indices
        forms[family] = [
            dict(candidate_id=bank.candidates[i].identifier, candidate_index=int(i),
                 model_method=aliases[(bank.candidates[i].direction, bank.alpha_hashes[i])], draws=int(n))
            for i, n in zip(*np.unique(indices, return_counts=True))
        ]
    return choices, names, weights, total, forms


def _gate_diagnostics(bank, methods):
    frames = []
    for method, (index, report) in methods.items():
        entry = bank.candidates[index]
        if not report or entry.historical_key:
            continue
        mean, std, n, present, scorable = bank.panel[entry.direction, entry.evidence_step or H]
        uses_fitted_rule = entry.family in (*FAMILIES, "strict_cautious")
        param = entry.param if uses_fitted_rule else PROTOCOL["canonical"]
        _, _, _, diag = compute_gates(mean, std, n, entry.evidence_step or H, param, bank.same[entry.direction])
        active = diag["valid"] & uses_fitted_rule
        raw_pooled = np.divide(
            (n * np.where(n > 0, mean, 0)).sum(axis=1), n.sum(axis=1),
            out=np.full(len(n), np.nan), where=n.sum(axis=1) > 0,
        )
        frames.append(pd.DataFrame(dict(
            method=method, leaf=np.arange(len(entry.gate)), gate=entry.gate,
            n0=n[:, 0].astype(int), n1=n[:, 1].astype(int),
            n_present0=present[:, 0].astype(int), n_present1=present[:, 1].astype(int),
            n_scorable0=scorable[:, 0].astype(int), n_scorable1=scorable[:, 1].astype(int),
            mu0=mean[:, 0], mu1=mean[:, 1], mean_pooled=raw_pooled,
            mean_pooled_rule=diag["pooled_mean"],
            raw_disagreement=np.where((n > 0).all(axis=1), np.abs(mean[:, 0] - mean[:, 1]), 0),
            disagreement=diag["disagreement"], conflict=diag["conflict"],
            conditional_conflict=diag["conditional_conflict"],
            rule_disabled=param.get("disabled", False), rule_uses_evidence=uses_fitted_rule,
            candidate_same=bank.same[entry.direction],
            active0=active[:, 0], active1=active[:, 1],
            neutral0=active[:, 0] & (diag["signed"][:, 0] == 0),
            neutral1=active[:, 1] & (diag["signed"][:, 1] == 0),
            informative0=active[:, 0] & (diag["signed"][:, 0] != 0),
            informative1=active[:, 1] & (diag["signed"][:, 1] != 0),
        )))
    return pd.concat(frames, ignore_index=True)


def _write_model(stage, bank, dev, methods):
    indices = [index for index, _ in methods.values()]
    entries = [bank.candidates[index] for index in indices]
    curves = np.empty((len(entries), *dev["B"].shape), dtype=dev["B"].dtype)
    for j, index in enumerate(indices):
        curves[j] = bank.curve(index, dev)
    np.savez_compressed(
        stage / "private/model.npz", curves=curves, edges=dev["edges"],
        methods=np.asarray(list(methods)), leaf_gate=np.stack([candidate.gate for candidate in entries]),
        h=np.asarray([candidate.step for candidate in entries]),
        same_action=np.asarray([not candidate.historical_key for candidate in entries]),
        direction=np.asarray([candidate.direction for candidate in entries]),
        report_method=np.asarray([report for _, report in methods.values()]),
    )


def _write_results(stage, year, bank, scorer, scores, methods, cv, cv_company, cv_folds, bootstrap):
    choices, names, weights, totals, forms = bootstrap
    identifiers = np.asarray([candidate.identifier for candidate in bank.candidates])
    _require(len(np.unique(identifiers)) == len(identifiers), "Duplicate registered candidate identifier.")
    np.savez_compressed(stage / "private/development_scores.npz", scores=scores,
                        candidate_ids=identifiers, codes=scorer.codes, states=np.asarray(STATES))
    np.savez_compressed(stage / "private/bootstrap_choices.npz", **choices, candidate_ids=identifiers,
                        codes=scorer.codes, weights=weights, weight_totals=totals)
    np.savez_compressed(stage / "private/bootstrap_method_names.npz", **names)
    pd.DataFrame(cv_company).to_parquet(stage / "private/development_cv_company.parquet", index=False)
    _gate_diagnostics(bank, methods).to_parquet(stage / "private/gate_diagnostics.parquet", index=False)
    pd.DataFrame(cv).to_csv(stage / "results/development_cv_summary.csv", index=False)
    pd.DataFrame(cv_folds).to_csv(stage / "results/development_cv_folds.csv", index=False)
    pd.DataFrame([dict(year=year, family=family, **row) for family, rows in forms.items() for row in rows]
                 ).to_csv(stage / "results/bootstrap_selection_summary.csv", index=False)

    by_candidate = {}
    for procedure, pool in bank.pools.items():
        for index in pool:
            by_candidate.setdefault(index, []).append(procedure)
    selected_names = {}
    for method, (index, report) in methods.items():
        if report:
            selected_names.setdefault(index, []).append(method)
    canonical_indices = {}
    ledger, chosen = [], {}
    for i, average in enumerate(scores.mean(axis=1)):
        representative = canonical_indices.setdefault(bank.prediction_keys[i], i)
        record = bank.ledger_record(i)
        loss = {f"IBS_{state}": float(value) for state, value in zip(STATES, average)}
        for method in selected_names.get(i, ()):
            chosen[method] = dict(record, **loss, selection_pool_size=len(bank.pools.get(method, ())))
        ledger.append(dict(
            year=year, **record, **loss, status="scored",
            registered_pools="|".join(by_candidate.get(i, ())),
            prediction_representative=identifiers[representative], reused_prediction=i != representative,
            selected_methods="|".join(selected_names.get(i, ())),
        ))
    pd.DataFrame(ledger).to_csv(stage / "results/development_candidates.csv", index=False)
    return chosen


def develop(root, year):
    """Fit one year's registered development gates without opening outer labels."""
    root = Path(root).resolve()
    out = root / f"year_{year}"
    _require(year in YEARS, f"Unknown deployment year {year}.")
    _require(not out.exists() and not (root / "audit/selection_locked.json").exists(),
             f"Development output for {year} or the all-year lock already exists.")
    registration = _read_registration(root)
    dev, panel, cache_hashes = _load_cache(root, year)
    bank, fixed = _registered_bank(dev, panel)
    scorer = DevelopmentScoring(dev)
    memo = {}
    scores = scorer.score_new(bank, range(len(bank.candidates)), memo)
    _require(np.isfinite(scores).all(), "Nonfinite development scores.")
    means = scores.mean(axis=1)
    selected, cv, cv_company, cv_folds = _cross_validation(bank, scores, means, scorer.codes, year)
    methods = {**fixed, **selected}
    es = bank.candidates[selected["E_Strong"]]
    for label, original, family in [
        ("Strict_at_E", "E_ER", "strict"), ("ER_at_Strict", "D_Strict", "er"),
        ("Strict_at_EStrong", "E_Strong", "strict_cautious" if es.family == "cautious" else "strict"),
    ]:
        source = bank.candidates[selected[original]]
        # The swap has its own public record, even when it exactly matches a searched candidate.
        swapped = bank.fitted(source.direction, f"swap_{label}", source.step, source.evidence_step,
                              source.param, (family,))
        methods[label] = swapped[family]
    scores = scorer.score_new(bank, range(len(bank.candidates)), memo)
    _require(set(methods) == set(REPORT_METHODS), "The reported development method list changed.")
    methods = {method: (methods[method], True) for method in REPORT_METHODS}
    primary_canonical_er = bank.candidates[methods["Canonical_ER"][0]]
    primary_canonical_strict = bank.candidates[methods["Canonical_Strict"][0]]
    panel_mean, panel_std, panel_n, *_ = bank.panel[LINEAR, H]
    _, _, _, canonical_diag = compute_gates(
        panel_mean, panel_std, panel_n, H, PROTOCOL["canonical"], bank.same[LINEAR],
    )
    one_or_none = canonical_diag["valid"].sum(axis=1) <= 1
    all_neutral = (canonical_diag["signed"] == 0).all(axis=1)
    er_gate, strict_gate = primary_canonical_er.gate, primary_canonical_strict.gate
    one_panel_error = float(np.abs(er_gate[one_or_none] - strict_gate[one_or_none]).max(initial=0.0))
    _require(one_panel_error < PROTOCOL["probability_tolerance"]
             and not er_gate[all_neutral].any() and not strict_gate[all_neutral].any(),
             "Canonical ER and strict ordinary differ outside the double-active informative branch.")
    bootstrap = _bootstrap(bank, scorer.codes, scores, methods)
    verified_indices = {index for index, _ in methods.values()}
    search_checks = {}
    search_indices = sorted(set().union(*map(set, bank.pools.values())) - verified_indices)
    for index in search_indices:
        entry = bank.candidates[index]
        if entry.param["disabled"]:
            continue
        key = (entry.direction, entry.policy, entry.step, entry.evidence_step, entry.family)
        previous = search_checks.get(key)
        if previous is None or bank.mean_alpha[index] > bank.mean_alpha[previous]:
            search_checks[key] = index
    _require(len(search_checks) == 7 * len(FAMILIES),
             "Independent score check must cover every registered treatment and operator.")
    verified_indices.update(search_checks.values())
    errors = np.array([scorer.verify(bank, i, scores[i]) for i in sorted(verified_indices)])
    development_summary = dict(
        status="passed", year=year, **registration, cache_sha256=cache_hashes,
        companies=len(scorer.codes), company_weeks=len(scorer.route),
        role="old_certify_retrospective_development", development_and_oob_disjoint=True,
        test_labels_opened=False, other_year_scores_used=False, forests_trained=0,
        objective="company-equal forest joint IBS on all observable weeks",
        candidate_count=len(bank.candidates), unique_prediction_score_count=len(memo),
        independent_score_checks=len(verified_indices),
        independently_checked_nonreport_candidates=[
            bank.candidates[i].identifier for i in search_checks.values()
        ],
        direct_forest_score_error_max=float(errors[:, 0].max()),
        independent_integral_error_max=float(errors[:, 1].max()),
        canonical_er_strict_at_most_one_active_max_gate_error=one_panel_error,
        canonical_leaves_with_at_most_one_active_panel=int(one_or_none.sum()),
        canonical_leaves_all_neutral=int(all_neutral.sum()),
        canonical_all_neutral_gates_zero=True,
        bootstrap_replicates=PROTOCOL["bootstrap_reps"],
        bootstrap_zero_development_weight_reps=int((bootstrap[3] == 0).sum()),
        bootstrap_extra_models=sum(not report for _, report in methods.values()),
    )
    with TemporaryDirectory(prefix=f".develop_{year}_", dir=root) as temporary:
        stage = Path(temporary) / out.name
        stage.mkdir(mode=0o700)
        for name in ("private", "audit", "results"):
            (stage / name).mkdir(mode=0o700 if name == "private" else 0o755)
        _write_model(stage, bank, dev, methods)
        chosen = _write_results(stage, year, bank, scorer, scores, methods, cv, cv_company, cv_folds, bootstrap)
        cache = root / f"cache/year_{year}"
        _require(
            _read_registration(root) == registration
            and all(digest(cache / name) == value for name, value in cache_hashes.items()),
            f"Development inputs changed while scoring {year}.",
        )
        private_hashes = {f"{name}_sha256": digest(stage / f"private/{name}.npz") for name in LOCK_ARCHIVES}
        private_hashes["development_scores_sha256"] = digest(stage / "private/development_scores.npz")
        js(stage / "audit/development.json", development_summary)
        js(stage / "audit/selection_locked.json", dict(
            status="locked", year=year, locked_at_utc=_stamp(), **registration, **private_hashes,
            development_sha256=digest(stage / "audit/development.json"), selected=chosen,
            bootstrap_replicates=PROTOCOL["bootstrap_reps"],
            bootstrap_family_choice_counts={family: len(rows) for family, rows in bootstrap[-1].items()},
        ))
        _require(not out.exists() and not (root / "audit/selection_locked.json").exists(),
                 f"Concurrent development or lock exists for {year}.")
        stage.rename(out)
    print(f"DEVELOP_COMPLETE {year}: {len(bank.candidates)} candidates, {len(memo)} scored predictions, "
          f"{development_summary['bootstrap_extra_models']} bootstrap-only models", flush=True)
    return development_summary


def lock_all(root):
    """Publish the all-year lock exclusively after authenticating every annual fit."""
    root = Path(root).resolve()
    destination = root / "audit/selection_locked.json"
    _require(not destination.exists(), "The all-year selection lock already exists.")
    registration = _read_registration(root)
    years = {}
    unique_companies = set()
    latest = datetime.now(timezone.utc)
    for year in YEARS:
        annual = root / f"year_{year}"
        lock_path = annual / "audit/selection_locked.json"
        locked = _load_json(lock_path)
        development_path = annual / "audit/development.json"
        development = _load_json(development_path)
        when = datetime.fromisoformat(locked["locked_at_utc"])
        _require(
            locked["status"] == "locked" and development["status"] == "passed"
            and locked["year"] == development["year"] == year
            and development["development_and_oob_disjoint"]
            and not development["test_labels_opened"] and not development["other_year_scores_used"]
            and when.tzinfo is not None and when <= latest
            and set(locked["selected"]) == set(REPORT_METHODS)
            and all(locked[key] == development[key] == value for key, value in registration.items())
            and digest(development_path) == locked["development_sha256"],
            f"Annual gate selection or development audit did not pass for {year}.",
        )
        cache = root / f"cache/year_{year}"
        _require(all(digest(cache / name) == sha for name, sha in development["cache_sha256"].items()),
                 f"The frozen development cache changed after selection for {year}.")
        years[str(year)] = {f"{name}_sha256": digest(annual / f"private/{name}.npz") for name in LOCK_ARCHIVES}
        _require(all(locked[key] == sha for key, sha in years[str(year)].items()),
                 f"The locked model or bootstrap archive changed for {year}.")
        score_path = annual / "private/development_scores.npz"
        _require(digest(score_path) == locked["development_scores_sha256"],
                 f"The development score archive changed for {year}.")
        years[str(year)].update(annual_lock_sha256=digest(lock_path), development_scores_sha256=digest(score_path))
        with np.load(score_path, allow_pickle=False) as score_archive:
            codes = score_archive["codes"]
            _require(len(np.unique(codes)) == EXPECTED_DEVELOPMENT[year],
                     f"Unexpected locked development company count for {year}.")
            unique_companies.update(codes.tolist())
    _require(len(unique_companies) == 45, "The shared development cohorts differ from the 45-company registry.")
    _require(_read_registration(root) == registration, "The source registration changed during locking.")
    record = dict(status="locked", locked_at_utc=_stamp(), **registration, years=years,
                  development_companies_distinct=len(unique_companies),
                  development_company_years=sum(EXPECTED_DEVELOPMENT.values()),
                  all_years_locked_before_outer_scoring=True)
    with TemporaryDirectory(prefix=".selection_lock_", dir=destination.parent) as temporary:
        staged = Path(temporary) / destination.name
        js(staged, record)
        os.link(staged, destination)
    print(f"SELECTION_LOCKED {', '.join(years)}", flush=True)
    return record
