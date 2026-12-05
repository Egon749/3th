"""Select E06 gates on the frozen annual development cohorts and lock all three years."""

from argparse import ArgumentParser
from contextlib import contextmanager
from copy import copy
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
MAIN = HERE.parent / "er_action"
REPO = HERE.parents[1]
sys.path.insert(0, str(MAIN))
import select_gates as engine


PROTOCOL = engine._load_json(HERE / "protocol.json")
BRIDGE_PROTOCOL = engine._load_json(HERE / "bridge_protocol.json")
EXPERIMENT = "E06"
YEARS = tuple(PROTOCOL["years"])
DIRECTION = "linear"
STEP = 0.25
TREE_COUNT = 96
BACKGROUNDS = ("context", "bridge")
REPORT_METHODS = (
    "B_Base", "B_Global_h025", "C_Count_h025", "D_Pooled", "D_Strict", "E_ER", "E_Cautious",
    "D_Strong", "E_Strong", "Strict_at_E", "ER_at_Strict", "Strict_at_EStrong",
    "Canonical_ER", "Canonical_Strict",
    "Bridge_D_Strong", "Bridge_E_Strong", "Bridge_Canonical_ER", "Bridge_Canonical_Strict",
)
CACHE_FILES = (
    "private/development.npz", "private/panel_gains.parquet", "private/company_gains.parquet",
    "audit/context_cache.json",
)
LOCK_ARCHIVES = (*engine.LOCK_ARCHIVES, "development_scores")
_CONTEXT_SOURCES = ("select_context.py", "cache.py", "protocol.json", "bridge_protocol.json")
_MAIN_SOURCES = ("select_gates.py", "gates.py", "protocol.json")


def _registration(root):
    registered_path = root / "audit/registered_protocol.json"
    source_freeze_path = root / "audit/development_source_freeze.json"
    parent_lock_path = root.parent / "audit/selection_locked.json"
    protocol_path = HERE / "protocol.json"
    bridge_path = HERE / "bridge_protocol.json"
    bridge_registration_path = root / "audit/bridge_registration.json"
    bridge = engine._load_json(bridge_registration_path)
    registered = engine._load_json(registered_path)
    frozen = engine._load_json(source_freeze_path)
    parent_lock = engine._load_json(parent_lock_path)
    protocol_hash, parent_hash = engine.digest(protocol_path), engine.digest(parent_lock_path)
    registered_at = datetime.fromisoformat(registered["registered_at_utc"])
    parent_registration_hash = engine.digest(registered_path)
    bridge_hash = engine.digest(bridge_path)
    bridge_at = datetime.fromisoformat(bridge["registered_at_utc"])
    comparison_hash = registered["main_comparison_sha256"]
    engine._require(
        registered["protocol"] == engine._load_json(protocol_path) == PROTOCOL
        and registered["protocol_sha256"] == protocol_hash
        and PROTOCOL["experiment_id"] == EXPERIMENT
        and PROTOCOL["status"] == "exploratory_after_main_results"
        and PROTOCOL["direction"] == DIRECTION and PROTOCOL["h"] == STEP
        and PROTOCOL["no_retraining"] and PROTOCOL["no_primary_replacement"]
        and PROTOCOL["parent_version"] == engine.PROTOCOL["version"]
        and YEARS == engine.YEARS
        and registered["main_model_lock_sha256"] == parent_hash
        and registered["main_results_already_viewed"] is True
        and registered["context_data_computation_not_started"] is True
        and isinstance(comparison_hash, str) and len(comparison_hash) == 64
        and all(char in "0123456789abcdef" for char in comparison_hash)
        and registered_at.tzinfo is not None and registered_at <= datetime.now(timezone.utc)
        and parent_lock["status"] == "locked" and set(parent_lock["years"]) == set(map(str, YEARS))
        and parent_lock["protocol_sha256"] == engine.digest(MAIN / "protocol.json")
        and bridge["protocol"] == engine._load_json(bridge_path) == BRIDGE_PROTOCOL
        and bridge["source_sha256"] == bridge_hash
        and bridge["main_model_lock_sha256"] == parent_hash
        and bridge["parent_registration_sha256"] == parent_registration_hash
        and bridge["context_data_computation_not_started"] is True
        and bridge_at.tzinfo is not None and registered_at <= bridge_at <= datetime.now(timezone.utc)
        and BRIDGE_PROTOCOL["experiment_id"] == EXPERIMENT and BRIDGE_PROTOCOL["h"] == STEP
        and BRIDGE_PROTOCOL["trees"] == TREE_COUNT and BRIDGE_PROTOCOL["no_new_external_selection"],
        "E06 registration, immutable parent selection, or frozen experiment protocol differs.",
    )
    covered = set()
    for item in frozen["files"]:
        path = REPO / item["path"]
        if not path.is_file():
            path = HERE / item["path"]
        path = path.resolve()
        engine._require(
            path.is_relative_to(REPO) and path.is_file() and engine.digest(path) == item["sha256"],
            f"Frozen E06 source differs from the recorded hash: {item['path']}",
        )
        covered.add(path)
    required = {HERE / name for name in _CONTEXT_SOURCES} | {MAIN / name for name in _MAIN_SOURCES}
    engine._require(required <= covered, "The E06 source freeze is incomplete.")
    return {
        "experiment_id": EXPERIMENT, "protocol_sha256": protocol_hash,
        "registered_protocol_sha256": parent_registration_hash,
        "bridge_protocol_sha256": bridge_hash,
        "bridge_registration_sha256": engine.digest(bridge_registration_path),
        "development_source_freeze_sha256": engine.digest(source_freeze_path),
        "main_model_lock_sha256": parent_hash, "main_comparison_sha256": comparison_hash,
        "main_results_already_viewed": True,
    }


def _hash_cache(root, year):
    cache = root / f"cache/year_{year}"
    return {name: engine.digest(cache / name) for name in CACHE_FILES}


def _load_development(root, year, registration):
    cache = root / f"cache/year_{year}"
    saved = _hash_cache(root, year)
    receipt = engine._load_json(cache / "audit/context_cache.json")
    parent_development = root.parent / f"cache/year_{year}/private/development.npz"
    engine._require(
        receipt["status"] == "passed" and receipt["year"] == year and float(receipt["h"]) == STEP
        and int(receipt["source_number_trees"]) == int(receipt["gain_scale_to_gate_units"]) == TREE_COUNT
        and Path(receipt["main_run"]).resolve() == root.parent
        and receipt["protocol_sha256"] == registration["protocol_sha256"]
        and receipt["main_comparison_sha256"] == registration["main_comparison_sha256"]
        and receipt["main_selection_lock_sha256"] == registration["main_model_lock_sha256"]
        and receipt["bridge_protocol_sha256"] == registration["bridge_protocol_sha256"]
        and receipt["bridge_registration_sha256"] == registration["bridge_registration_sha256"]
        and set(receipt["backgrounds"]) == set(BACKGROUNDS)
        and receipt["main_development_sha256"] == saved["private/development.npz"] == engine.digest(parent_development)
        and receipt["original_membership_equal"] and receipt["original_action_support_equal"]
        and receipt["all_background_trees_company_oob"]
        and receipt["every_action_tree_in_its_company_oob_background"] and receipt["inputs_unchanged"]
        and receipt["test_labels_opened"] is False and receipt["forests_trained"] == 0,
        f"E06 cache lineage or OOB proof did not pass for {year}.",
    )
    with np.load(cache / "private/development.npz", allow_pickle=False) as archive:
        dev = {key: archive[key] for key in (
            "B", "T", "Pooled_AJ", "codes", "routes", "edges", "horizon", "time", "event",
        )}
    base, target, pooled = (dev[key] for key in ("B", "T", "Pooled_AJ"))
    codes, routes, edges = (dev[key] for key in ("codes", "routes", "edges"))
    horizon, time, event = (dev[key] for key in ("horizon", "time", "event"))
    engine._require(
        codes.ndim == 1 and codes.dtype.kind == "U" and (codes != "").all()
        and len(np.unique(codes)) == engine.EXPECTED_DEVELOPMENT[year]
        and edges.ndim == 1 and len(edges) > 0
        and np.array_equal(edges, np.arange(30, 30 * (len(edges) + 1), 30))
        and base.shape == target.shape == pooled.shape == (len(base), len(edges), 3)
        and np.array_equal(base[..., 1], pooled[..., 1]) and np.array_equal(target[..., 1], pooled[..., 1])
        and routes.shape == (len(codes), TREE_COUNT) and np.issubdtype(routes.dtype, np.integer)
        and (routes >= 0).all() and (routes < len(base)).all()
        and horizon.shape == time.shape == event.shape == codes.shape
        and np.isfinite(horizon).all() and ((horizon > 0) & (horizon <= edges[-1])).all()
        and np.isfinite(time).all() and (time >= 0).all() and np.isin(event, (0, 1, 2)).all()
        and not np.any((event == 0) & (time < horizon - 1e-8)),
        f"Invalid fixed development data for E06/{year}.",
    )
    company_keys = ["code", "leaf", "panel"]
    companies = pd.read_parquet(cache / "private/company_gains.parquet", columns=["background", *company_keys])
    engine._require(
        (companies.empty or set(companies.background) == set(BACKGROUNDS))
        and np.isin(companies.panel, (0, 1)).all() and set(companies.code).isdisjoint(codes)
        and companies.groupby("code").panel.nunique().le(1).all(),
        "An E06 panel company is a development company or is in both panels.",
    )
    membership = [companies.loc[companies.background.eq(name), company_keys].sort_values(company_keys)
                  .reset_index(drop=True) for name in BACKGROUNDS]
    engine._require(membership[0].equals(membership[1]) and not membership[0].duplicated().any(),
                    "E06 background company/leaf/panel memberships differ.")
    return dev, saved


def _load_panels(root, year, base, target):
    panel = pd.read_parquet(root / f"cache/year_{year}/private/panel_gains.parquet", columns=[
        "background", "direction", "h", "leaf", "panel", "n_action", "n_present", "n_scorable",
        "mean_joint", "std_joint", "mean_raw_joint", "std_raw_joint",
    ]).sort_values(["leaf", "panel"])
    engine._require(
        set(panel.background) == set(BACKGROUNDS)
        and panel.direction.eq(DIRECTION).all() and panel.h.eq(STEP).all(),
        "E06 requires both registered backgrounds on the common linear action.",
    )
    same = np.equal(base, target).all(axis=(1, 2))
    backgrounds, errors = {}, {}
    support = None
    for background in BACKGROUNDS:
        part = panel.loc[panel.background.eq(background)]
        engine._require(
            np.array_equal(part.leaf.to_numpy(), np.repeat(np.arange(len(base)), 2))
            and np.array_equal(part.panel.to_numpy(), np.tile((0, 1), len(base))),
            f"Missing, duplicated or misaligned E06 leaf panels for {background}.",
        )
        mean, std, n, present, scorable = (
            part[col].to_numpy(float).reshape(-1, 2)
            for col in ("mean_joint", "std_joint", "n_action", "n_present", "n_scorable")
        )
        counts = np.stack((n, present, scorable))
        engine._require(
            np.isfinite(counts).all() and (counts == np.floor(counts)).all()
            and ((0 <= n) & (n <= scorable) & (scorable <= present)).all()
            and not n[same].any() and (support is None or np.array_equal(counts, support)),
            f"Invalid or changed E06 company support across backgrounds for {background}.",
        )
        support = counts
        raw_mean = part.mean_raw_joint.to_numpy(float).reshape(-1, 2)
        raw_std = part.std_raw_joint.to_numpy(float).reshape(-1, 2)
        error = 0.0
        for used, unscaled, active in ((mean, raw_mean, n > 0), (std, raw_std, n >= 2)):
            expected = unscaled[active] * TREE_COUNT
            observed = used[active]
            engine._require(
                np.isfinite(expected).all() and np.isfinite(observed).all()
                and np.allclose(observed, expected, atol=1e-14, rtol=1e-12),
                f"Incorrect common 96-fold scale in E06 {background} gate inputs.",
            )
            error = max(error, float(np.abs(observed - expected).max(initial=0.0)))
        backgrounds[background] = {(DIRECTION, STEP): (mean, std, n, present, scorable)}
        errors[background] = error
    return backgrounds, errors


@contextmanager
def _using_panels(bank, panel):
    original = bank.panel
    bank.panel = panel
    try:
        yield
    finally:
        bank.panel = original


def _fit_grid(bank, panels, policy):
    grid = {family: [] for family in engine.FAMILIES}
    with _using_panels(bank, panels):
        for param in engine.GRID:
            configured = bank.fitted(DIRECTION, policy, STEP, STEP, param, engine.FAMILIES)
            for family, index in configured.items():
                grid[family].append(index)
    engine._require(all(len(indices) == 82 for indices in grid.values()), "An E06 operator budget changed.")
    return grid


def _bank(dev, panels):
    base = dev["B"]
    bank = engine.CandidateBank(base, {DIRECTION: dev["T"]}, panels["context"])
    context = _fit_grid(bank, panels["context"], "paired")
    bridge = _fit_grid(bank, panels["bridge"], "bridge_paired")
    for method, family in (("D_Pooled", "pooled"), ("D_Strict", "strict"),
                           ("E_ER", "er"), ("E_Cautious", "cautious")):
        bank.pools[method] = context[family]
    for prefix, grid in (("", context), ("Bridge_", bridge)):
        for side, families in (("D", engine.ORDINARY), ("E", engine.EVIDENCE)):
            bank.pools[f"{prefix}{side}_Strong"] = [index for family in families for index in grid[family]]
    engine._require(
        len(bank.candidates) == 656 and all(
            len(bank.pools[m]) == 164 for m in ("D_Strong", "E_Strong", "Bridge_D_Strong", "Bridge_E_Strong")
        ),
        "The registered E06 and bridge budgets differ.",
    )
    n = panels["context"][DIRECTION, STEP][2].sum(axis=1)
    fixed = {
        "B_Base": bank.add(engine.Candidate(
            "B_Base", DIRECTION, "fixed", "base", 0, 0, {}, np.zeros(len(base)),
        )),
        "B_Global_h025": bank.add(engine.Candidate(
            "B_Global_h025", DIRECTION, "fixed", "global", STEP, STEP, {}, np.ones(len(base)),
        )),
        "C_Count_h025": bank.add(engine.Candidate(
            "C_Count_h025", DIRECTION, "fixed", "count", STEP, STEP, {"c": 5}, n / (n + 5),
        )),
    }
    for background, prefix, policy in (("context", "", "paired"), ("bridge", "Bridge_", "bridge_paired")):
        with _using_panels(bank, panels[background]):
            canonical = bank.fitted(DIRECTION, policy, STEP, STEP, engine.PROTOCOL["canonical"], ("er", "strict"))
        fixed[f"{prefix}Canonical_ER"] = canonical["er"]
        fixed[f"{prefix}Canonical_Strict"] = canonical["strict"]
    return bank, fixed


def _selected_models(bank, fixed, selection):
    methods = {**fixed, **selection}
    selected_e = bank.candidates[selection["E_Strong"]]
    for method, source_name, family in (
        ("Strict_at_E", "E_ER", "strict"),
        ("ER_at_Strict", "D_Strict", "er"),
        ("Strict_at_EStrong", "E_Strong", "strict_cautious" if selected_e.family == "cautious" else "strict"),
    ):
        source = bank.candidates[selection[source_name]]
        methods[method] = bank.fitted(DIRECTION, f"swap_{method}", STEP, STEP, source.param, (family,))[family]
    engine._require(set(methods) == set(REPORT_METHODS) and len(bank.candidates) == 666,
                    "The E06 candidate and reporting ledger differs from the registered scope.")
    return {method: (methods[method], True) for method in REPORT_METHODS}


def _verify_scores(bank, scorer, methods, scores):
    picked = {idx for idx, _ in methods.values()}
    reported = {idx for idx, report in methods.values() if report}
    checked = {}
    for background, prefix in (("context", ""), ("bridge", "Bridge_")):
        for side, families in (("D", engine.ORDINARY), ("E", engine.EVIDENCE)):
            pool = bank.pools[f"{prefix}{side}_Strong"]
            for family in families:
                remaining = [
                    index for index in pool if index not in reported and bank.candidates[index].family == family
                    and not bank.candidates[index].param["disabled"]
                ]
                idx = max(remaining, key=lambda index: bank.mean_alpha[index])
                checked[f"{background}_{family}"] = bank.candidates[idx].identifier
                picked.add(idx)
    errors = np.asarray([scorer.verify(bank, i, scores[i]) for i in sorted(picked)])
    return dict(
        independent_score_checks=len(picked), independently_checked_nonreport_candidates=checked,
        direct_forest_score_error_max=float(errors[:, 0].max()),
        independent_integral_error_max=float(errors[:, 1].max()),
    )


def _verify_canonical(bank, methods, panels):
    result = {}
    for background, prefix in (("context", ""), ("bridge", "Bridge_")):
        mean, std, n, *_ = panels[background][DIRECTION, STEP]
        er, strict, _, diag = engine.compute_gates(
            mean, std, n, STEP, engine.PROTOCOL["canonical"], bank.same[DIRECTION],
        )
        at_most_one = diag["valid"].sum(axis=1) <= 1
        neutral = (diag["signed"] == 0).all(axis=1)
        error = float(np.abs(er[at_most_one] - strict[at_most_one]).max(initial=0.0))
        engine._require(
            error < engine.PROTOCOL["probability_tolerance"] and not er[neutral].any() and not strict[neutral].any()
            and np.array_equal(er, bank.candidates[methods[f"{prefix}Canonical_ER"][0]].gate)
            and np.array_equal(strict, bank.candidates[methods[f"{prefix}Canonical_Strict"][0]].gate),
            f"E06 {background} canonical rules differ outside the double-active informative branch.",
        )
        result[background] = dict(leaves_at_most_one_active=int(at_most_one.sum()),
                                  er_strict_at_most_one_active_max_gate_error=error,
                                  all_neutral_gates_zero=True)
    return result


def _bootstrap(bank, codes, scores, methods):
    choices, names, weights, totals, forms = engine._bootstrap(bank, codes, scores, methods)
    bridge = copy(bank)
    bridge.pools = {name: bank.pools[f"Bridge_{name}"] for name in ("D_Strong", "E_Strong")}
    b_choices, b_names, b_weights, b_totals, b_forms = engine._bootstrap(bridge, codes, scores, methods)
    engine._require(np.array_equal(weights, b_weights) and np.array_equal(totals, b_totals),
                    "E06 and bridge received different company bootstrap weights.")
    return (
        choices | {f"Bridge_{side}": vals for side, vals in b_choices.items()},
        names | {f"Bridge_{side}": vals for side, vals in b_names.items()},
        weights, totals, forms | {f"Bridge_{side}": vals for side, vals in b_forms.items()},
    )


def _background(candidate):
    if candidate.policy == "fixed":
        return "shared"
    return "bridge" if candidate.policy == "bridge_paired" else "context"


def _write_model(stage, bank, dev, methods):
    indices = [index for index, _ in methods.values()]
    entries = [bank.candidates[index] for index in indices]
    curves = np.empty((len(entries), *dev["B"].shape), dtype=dev["B"].dtype)
    for row, index in enumerate(indices):
        curves[row] = bank.curve(index, dev)
    np.savez_compressed(
        stage / "private/model.npz", curves=curves, edges=dev["edges"], methods=np.asarray(list(methods)),
        leaf_gate=np.stack([entry.gate for entry in entries]), h=np.asarray([entry.step for entry in entries]),
        same_action=np.ones(len(entries), dtype=bool), direction=np.full(len(entries), DIRECTION),
        evidence_background=np.asarray([_background(entry) for entry in entries]),
        report_method=np.asarray([report for _, report in methods.values()]),
    )


def _write_results(stage, year, bank, scorer, scores, methods, panels, cv, cv_company, cv_folds, bootstrap):
    choices, names, weights, totals, forms = bootstrap
    identifiers = np.asarray([entry.identifier for entry in bank.candidates])
    engine._require(len(np.unique(identifiers)) == len(identifiers), "Duplicate E06 candidate identifiers.")
    private, results = stage / "private", stage / "results"
    np.savez_compressed(private / "development_scores.npz", scores=scores, candidate_ids=identifiers,
                        codes=scorer.codes, states=np.asarray(engine.STATES))
    np.savez_compressed(private / "bootstrap_choices.npz", **choices, candidate_ids=identifiers,
                        codes=scorer.codes, weights=weights, weight_totals=totals)
    np.savez_compressed(private / "bootstrap_method_names.npz", **names)
    pd.DataFrame(cv_company).to_parquet(private / "development_cv_company.parquet", index=False)
    pd.DataFrame(cv).to_csv(results / "development_cv_summary.csv", index=False)
    pd.DataFrame(cv_folds).to_csv(results / "development_cv_folds.csv", index=False)
    pd.DataFrame([dict(year=year, family=family, **row) for family, rows in forms.items() for row in rows]
                 ).to_csv(results / "bootstrap_selection_summary.csv", index=False)
    diagnostic_frames = []
    for background in BACKGROUNDS:
        use = {method: value for method, value in methods.items()
               if value[1] and method.startswith("Bridge_") == (background == "bridge")}
        with _using_panels(bank, panels[background]):
            diag = engine._gate_diagnostics(bank, use)
            diagnostic_frames.append(diag.assign(background=diag.method.map({
                method: _background(bank.candidates[index]) for method, (index, _) in use.items()
            })))
    pd.concat(diagnostic_frames, ignore_index=True).to_parquet(private / "gate_diagnostics.parquet", index=False)

    membership, selected, previous, ledger, chosen = {}, {}, {}, [], {}
    for procedure, pool in bank.pools.items():
        for index in pool:
            membership.setdefault(index, []).append(procedure)
    for method, (index, report) in methods.items():
        if report:
            selected.setdefault(index, []).append(method)
    for index, mean in enumerate(scores.mean(axis=1)):
        entry = bank.candidates[index]
        record = dict(bank.ledger_record(index), background=_background(entry))
        loss = {f"IBS_{state}": float(value) for state, value in zip(engine.STATES, mean)}
        for method in selected.get(index, ()):
            chosen[method] = dict(record, **loss, selection_pool_size=len(bank.pools.get(method, ())))
        representative = previous.setdefault(bank.prediction_keys[index], index)
        ledger.append(dict(
            year=year, **record, **loss, status="scored",
            registered_pools="|".join(membership.get(index, ())),
            prediction_representative=identifiers[representative], reused_prediction=index != representative,
            selected_methods="|".join(selected.get(index, ())),
        ))
    pd.DataFrame(ledger).to_csv(results / "development_candidates.csv", index=False)
    return chosen


def develop(root, year):
    """Use only E06 OOB panel summaries and the original annual development data."""
    root = Path(root).resolve()
    out = root / f"year_{year}"
    selection_lock = root / "audit/selection_locked.json"
    engine._require(year in YEARS and not out.exists() and not selection_lock.exists(),
                    f"Unsupported or already developed E06 year {year}.")
    registration = _registration(root)
    dev, saved = _load_development(root, year, registration)
    panels, scale_error = _load_panels(root, year, dev["B"], dev["T"])
    bank, fixed = _bank(dev, panels)
    scorer = engine.DevelopmentScoring(dev)
    memo = {}
    scores = scorer.score_new(bank, range(len(bank.candidates)), memo)
    engine._require(np.isfinite(scores).all(), "Nonfinite E06 development scores.")
    selection, cv, cv_company, cv_folds = engine._cross_validation(
        bank, scores, scores.mean(axis=1), scorer.codes, year,
    )
    methods = _selected_models(bank, fixed, selection)
    scores = scorer.score_new(bank, range(len(bank.candidates)), memo)
    engine._require(np.isfinite(scores).all(), "Nonfinite E06 same-parameter contrast scores.")
    canonical_audit = _verify_canonical(bank, methods, panels)
    bootstrap = _bootstrap(bank, scorer.codes, scores, methods)
    score_audit = _verify_scores(bank, scorer, methods, scores)
    summary = dict(
        status="passed", year=year, **registration, cache_sha256=saved,
        stage="post_primary_exploratory_development", evidence="company-bootstrap-OOB forest marginal paired gain",
        gain_scale_to_gate_units=TREE_COUNT, gain_scale_regression_max_error=scale_error,
        registered_evidence_backgrounds=list(BACKGROUNDS),
        bridge_evidence="leaf background at the same single-tree perturbation h/96",
        frozen_parent_development_identical=True, development_and_oob_disjoint=True,
        test_labels_opened=False, other_year_scores_used=False, forests_trained=0,
        role="old_certify_retrospective_development", companies=len(scorer.codes),
        company_weeks=len(scorer.route), objective="company-equal complete observable-curve forest joint IBS",
        gate_cv_key=engine.PROTOCOL["gate_cv_key"], execution_step=STEP, registered_grid_rules=656,
        candidate_count=len(bank.candidates), unique_prediction_score_count=len(memo),
        bootstrap_replicates=engine.PROTOCOL["bootstrap_reps"],
        bootstrap_zero_development_weight_reps=int((bootstrap[3] == 0).sum()),
        bootstrap_extra_models=sum(not report for _, report in methods.values()),
        canonical_audit=canonical_audit, **score_audit,
    )
    with TemporaryDirectory(prefix=f".context_develop_{year}_", dir=root) as temporary:
        stage = Path(temporary) / out.name
        stage.mkdir(mode=0o700)
        for name in ("private", "audit", "results"):
            (stage / name).mkdir(mode=0o700 if name == "private" else 0o755)
        _write_model(stage, bank, dev, methods)
        chosen = _write_results(stage, year, bank, scorer, scores, methods, panels, cv, cv_company, cv_folds, bootstrap)
        engine._require(
            _registration(root) == registration and _hash_cache(root, year) == saved
            and engine.digest(root.parent / f"cache/year_{year}/private/development.npz")
            == saved["private/development.npz"],
            f"E06 frozen development sources changed while selecting {year}.",
        )
        private = {f"{name}_sha256": engine.digest(stage / f"private/{name}.npz") for name in LOCK_ARCHIVES}
        engine.js(stage / "audit/development.json", summary)
        engine.js(stage / "audit/selection_locked.json", dict(
            status="locked", year=year, locked_at_utc=engine._stamp(), **registration, **private,
            development_sha256=engine.digest(stage / "audit/development.json"), selected=chosen,
            bootstrap_replicates=engine.PROTOCOL["bootstrap_reps"],
            bootstrap_family_choice_counts={family: len(rows) for family, rows in bootstrap[-1].items()},
        ))
        engine._require(not out.exists() and not selection_lock.exists(),
                        f"Concurrent E06 output or all-year lock exists for {year}.")
        stage.rename(out)
    print(f"CONTEXT_DEVELOP_COMPLETE {year}: 656 grid candidates, {len(memo)} scored predictions, "
          f"{summary['bootstrap_extra_models']} bootstrap-only models", flush=True)
    return summary


def lock_all(root):
    """Publish the independent E06 lock atomically after checking all annual selections."""
    root = Path(root).resolve()
    destination = root / "audit/selection_locked.json"
    engine._require(not destination.exists(), "The independent E06 selection lock already exists.")
    registration = _registration(root)
    years = {}
    unique_companies = set()
    latest = datetime.now(timezone.utc)
    for year in YEARS:
        annual = root / f"year_{year}"
        lock_path = annual / "audit/selection_locked.json"
        dev_path = annual / "audit/development.json"
        locked = engine._load_json(lock_path)
        summary = engine._load_json(dev_path)
        when = datetime.fromisoformat(locked["locked_at_utc"])
        engine._require(
            locked["status"] == "locked" and summary["status"] == "passed"
            and locked["year"] == summary["year"] == year and when.tzinfo is not None and when <= latest
            and summary["frozen_parent_development_identical"] and summary["development_and_oob_disjoint"]
            and not summary["test_labels_opened"] and not summary["other_year_scores_used"]
            and set(locked["selected"]) == set(REPORT_METHODS)
            and all(locked[key] == summary[key] == value for key, value in registration.items())
            and engine.digest(dev_path) == locked["development_sha256"]
            and _hash_cache(root, year) == summary["cache_sha256"]
            and engine.digest(root.parent / f"cache/year_{year}/private/development.npz")
            == summary["cache_sha256"]["private/development.npz"],
            f"Annual E06 development or freeze acceptance failed for {year}.",
        )
        hashes = {f"{name}_sha256": engine.digest(annual / f"private/{name}.npz") for name in LOCK_ARCHIVES}
        engine._require(all(locked[key] == sha for key, sha in hashes.items()),
                        f"Annual E06 locked archive differs for {year}.")
        years[str(year)] = dict(**hashes, annual_lock_sha256=engine.digest(lock_path))
        with np.load(annual / "private/development_scores.npz", allow_pickle=False) as archive:
            codes = archive["codes"]
        engine._require(len(np.unique(codes)) == engine.EXPECTED_DEVELOPMENT[year],
                        f"Unexpected E06 development company count for {year}.")
        unique_companies.update(codes.tolist())
    engine._require(len(unique_companies) == 45 and _registration(root) == registration,
                    "E06 development cohorts or registered inputs differ at the all-year lock.")
    result = dict(
        status="locked", locked_at_utc=engine._stamp(), **registration, years=years,
        development_companies_distinct=len(unique_companies),
        development_company_years=sum(engine.EXPECTED_DEVELOPMENT.values()),
        all_years_locked_before_outer_scoring=True, no_primary_replacement=True,
    )
    with TemporaryDirectory(prefix=".context_selection_lock_", dir=destination.parent) as temporary:
        staged = Path(temporary) / destination.name
        engine.js(staged, result)
        os.link(staged, destination)
    print(f"CONTEXT_SELECTION_LOCKED {', '.join(years)}", flush=True)
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("develop", "lock"))
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--year", type=int, choices=YEARS)
    args = parser.parse_args()
    if args.stage == "develop":
        if args.year is None:
            parser.error("develop requires --year")
        develop(args.run, args.year)
    else:
        lock_all(args.run)
