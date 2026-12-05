"""Read the frozen ER artifacts and generate development-only action evidence."""

from argparse import ArgumentParser
from itertools import combinations
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


RESEARCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RESEARCH / "er_curve"))
from common import CFG, STATES, aj, digest, forest_predict, groups, hashed, js, load
from audit import direct_loss, local_artifact
from run import fload, inputs, route_forests
from mixture import score_curves

sys.path.insert(0, str(RESEARCH / "er_protected"))
from math_core import coherent, mix, recovery_target


DEFAULT_H = (0.1, 0.25, 0.5, 1.0)
NEARZERO_ENERGY = np.finfo(float).eps ** 2
SCORE_TOLERANCE = 1e-10
EXPECTED_SPLIT = {2023: (71, 32, 28), 2024: (51, 33, 29), 2025: (53, 36, 24)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _json(path):
    return json.loads(path.read_text())


def _fingerprint(records):
    return hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()


def _preservation_receipt(root):
    manifest = _json(root / "private/preservation_after.json")
    after = _json(root / "audit/preservation_after.json")
    before = _json(root / "audit/preservation_before.json")
    fingerprint = _fingerprint(manifest["records"])
    require(
        after["status"] == before["status"] == "passed"
        and after["unchanged"]
        and fingerprint == after["fingerprint"] == before["fingerprint"]
        and len(manifest["records"]) == after["files"] == before["files"],
        f"Previous preservation receipt did not match its manifest: {root}",
    )
    return manifest, {"files": after["files"], "fingerprint": fingerprint}


def _context(curve, year, fold):
    name = "full" if fold < 0 else f"fold{fold}"
    return curve / f"contexts/{year}_{name}"


def _freeze_inputs(v1, curve, protected, year):
    """Hash the files opened in this stage and match historical manifest entries."""
    protected_manifest, protected_receipt = _preservation_receipt(protected)
    _, curve_receipt = _preservation_receipt(curve)
    roots = {"v1": v1, "curve": curve, "protected": protected}
    manifest_roots = protected_manifest["roots"]
    curve_registered = Path(manifest_roots["previous_curve_run"])
    frozen_registered = Path(manifest_roots["FROZEN_RUN"])
    require(curve_registered.resolve() == curve, "Curve root mismatched archived protected inputs")
    require(
        (frozen_registered / "private/input_v1").resolve() == v1,
        "V1 root mismatched archived protected inputs",
    )
    registered = {
        (r["root"], r["path"]): (r["bytes"], r["sha256"])
        for r in protected_manifest["records"]
    }
    yr = f"year_{year}"
    paths = {
        "v1": [f"baseline/data/{year}_train.npz", f"baseline/data/{year}_train_rows.parquet"],
        "curve": [
            "audit/preservation_before.json", "audit/preservation_after.json",
            "private/preservation_after.json",
            f"{yr}/audit/selection.json", f"{yr}/private/model.npz",
            f"{yr}/private/test_routes.npz", "compare/split_summary.csv",
            *(f"year_{y}/private/company_roles.csv" for y in EXPECTED_SPLIT),
        ],
        "protected": [
            "audit/preservation_before.json", "audit/preservation_after.json",
            "private/preservation_after.json", "audit/final_verification.json",
            "compare/comparison_check.json",
            f"{yr}/audit/fit_locked.json", f"{yr}/private/model.npz",
            f"{yr}/private/test_routes.npz", f"{yr}/results/old_acceptance_retrospective.csv",
        ],
    }
    for fold in range(-1, CFG["crossfit_folds"]):
        context = _context(curve, year, fold).relative_to(curve)
        paths["curve"].extend(str(context / name) for name in [
            "private/roles.npz", "results/training.csv",
            *(f"private/models/seed{seed}.npz" for seed in CFG["seeds"]),
        ])
        extra = (
            ["private/network.npz", "private/leaves.csv", "private/evidence_diagnostics.parquet"]
            if fold < 0 else ["private/validation_routes.npz"]
        )
        paths["curve"].extend(str(context / name) for name in extra)
    records = []
    for source, relative_paths in paths.items():
        for relative in relative_paths:
            path = roots[source] / relative
            record = {
                "source": source, "path": relative, "bytes": path.stat().st_size,
                "sha256": digest(path),
            }
            if source != "protected":
                identity = (
                    ("FROZEN_RUN", f"private/input_v1/{relative}")
                    if source == "v1" else ("previous_curve_run", relative)
                )
                require(
                    registered.get(identity) == (record["bytes"], record["sha256"]),
                    f"Input not equal to protected-stage historical manifest: {source}/{relative}",
                )
            records.append(record)
    return roots, records, {"curve": curve_receipt, "protected": protected_receipt}


def _check_inputs_unchanged(roots, records):
    for record in records:
        path = roots[record["source"]] / record["path"]
        require(
            path.stat().st_size == record["bytes"] and digest(path) == record["sha256"],
            f"Frozen input changed while building: {path}",
        )


def _role_lineage(curve, firm, year):
    by_year = {
        y: pd.read_csv(curve / f"year_{y}/private/company_roles.csv", dtype={"code": str})
        for y in EXPECTED_SPLIT
    }
    pd.testing.assert_frame_equal(firm.reset_index(drop=True), by_year[year], check_dtype=False)
    dev, train, recent_train = {}, {}, {}
    for y, roles in by_year.items():
        require(not roles.code.duplicated().any(), f"Old company roles repeated a company in {y}")
        dev[y] = set(roles.loc[roles.role.eq("certify"), "code"])
        train[y] = set(roles.loc[roles.role.eq("train"), "code"])
        recent_train[y] = set(roles.loc[roles.role.eq("train") & roles.recent, "code"])
        require(len(dev[y]) == EXPECTED_SPLIT[y][2], f"Old development role size changed in {y}")
    pairs = []
    for earlier, later in combinations(by_year, 2):
        pairs.append({
            "earlier_year": earlier, "later_year": later,
            "overlap_development_companies": len(dev[earlier] & dev[later]),
            "earlier_development_in_later_training": len(dev[earlier] & train[later]),
            "earlier_development_in_later_recent_training": len(dev[earlier] & recent_train[later]),
        })
    return {
        "development_company_years": sum(map(len, dev.values())),
        "development_distinct_companies": len(set.union(*dev.values())),
        "year_pairs": pairs,
    }


def _audit_context(ctx, fold, source, rows, row_roles, row_folds, recent, firms):
    # The old locally generated archive stores held_companies in object dtype.
    roles = local_artifact(ctx / "private/roles.npz")
    training = row_roles == "train"
    held = np.zeros(len(rows), dtype=bool)
    if fold >= 0:
        held = training & (row_folds == fold)
        training = training & ~held
    train_codes = np.unique(source["groups"][training])
    held_codes = np.unique(source["groups"][held])
    require(np.array_equal(roles["training_row_ids"], source["row_ids"][training]), f"{ctx.name} training rows")
    require(np.array_equal(roles["held_row_ids"], source["row_ids"][held]), f"{ctx.name} held rows")
    require(np.array_equal(roles["training_companies"], train_codes), f"{ctx.name} training companies")
    require(set(roles["held_companies"]) == set(held_codes), f"{ctx.name} held companies")
    for outer_role in ("tune", "certify"):
        expected = set(firms.loc[firms.role.eq(outer_role), "code"])
        require(set(roles[f"outer_{outer_role}"]) == expected, f"{ctx.name} {outer_role} role")
        require(expected.isdisjoint(train_codes), f"{ctx.name} {outer_role} overlap")
    require(set(held_codes).isdisjoint(train_codes), f"{ctx.name} held company leakage into fit")

    forests = fload(ctx)
    training_summary = pd.read_csv(ctx / "results/training.csv").set_index("seed")
    for seed, forest in zip(CFG["seeds"], forests, strict=True):
        require(np.array_equal(forest.company_ids_, train_codes), f"{ctx.name} forest companies {seed}")
        require(forest.audit()["max_path_variables"] <= 2, f"{ctx.name} q>2 {seed}")
        require(
            forest.bootstrap_counts_.shape == (32, len(train_codes))
            and np.all(forest.bootstrap_counts_.sum(axis=1) == len(train_codes))
            and np.all(forest.bootstrap_counts_ >= 0),
            f"{ctx.name} bootstrap dimensions or counts {seed}",
        )
        saved = training_summary.loc[seed]
        require(
            saved.model_sha256 == digest(ctx / f"private/models/seed{seed}.npz")
            and saved.training_companies == len(train_codes)
            and saved.training_rows == int(training.sum())
            and saved.held_companies == len(held_codes)
            and bool(saved.trained) == (fold >= 0),
            f"{ctx.name} forest registration {seed}",
        )
    if fold < 0:
        return forests, training, None

    validation = held & recent
    route_pack = load(ctx / "private/validation_routes.npz")
    route_check = route_forests(forests, source["X_B"][validation])
    require(
        np.array_equal(route_pack["routes"], route_check)
        and np.array_equal(route_pack["row_ids"], source["row_ids"][validation])
        and np.array_equal(route_pack["company_ids"], source["groups"][validation]),
        f"{ctx.name} validation routing regression",
    )
    record = {
        "fold": fold, "train_companies": len(train_codes), "train_weeks": int(training.sum()),
        "held_companies": len(held_codes), "held_weeks": int(held.sum()),
        "scored_recent_companies": len(np.unique(route_pack["company_ids"])),
        "scored_recent_weeks": len(route_check), "fixed_routes_verified": True,
        "held_outside_all_member_forests": True,
    }
    return None, validation, record


def _audit_grid_support(forests, source, train, edges):
    """Reproduce the frozen common root support from the training rows and bootstraps."""
    time, event, weights = (source[k][train] for k in ("time", "event", "weight"))
    _, ci = np.unique(source["groups"][train], return_inverse=True)
    grid = np.arange(30, np.ceil(time.max() / 30) * 30 + 1, 30)
    prefixes = []
    for forest in forests:
        for counts in forest.bootstrap_counts_:
            w = weights * counts[ci]
            inbag = w > 0
            _, _, valid = aj(time[inbag], event[inbag], w[inbag], grid)
            stop = np.flatnonzero(~valid)
            prefixes.append(int(stop[0]) if len(stop) else len(grid))
    common = min(prefixes)
    require(common > 0 and np.array_equal(edges, grid[:common]), "Frozen grid is not common root support")
    return {
        "calendar_training_grid_last_edge_days": float(grid[-1]),
        "common_root_support_last_edge_days": float(grid[common - 1]),
        "max_tree_root_prefix_last_edge_days": float(grid[max(prefixes) - 1]),
        "trees_defining_common_root_prefix": prefixes.count(common),
        "tree_roots_checked": len(prefixes),
    }


def _protected_action(baseline, raw, identity_mask=None):
    target, cap = recovery_target(baseline, raw, s=None)
    raw_gap = np.max(np.abs(target - baseline), axis=(1, 2))
    # Rebuilding S can introduce roundoff at an unchanged curve point.
    equal_recovery = target[..., 2] == baseline[..., 2]
    target[equal_recovery] = baseline[equal_recovery]
    force_identity = np.zeros(len(baseline), dtype=bool) if identity_mask is None else identity_mask
    target[force_identity] = baseline[force_identity]
    cap[force_identity] = 0
    coherent(target)
    require(np.array_equal(target[..., 1], baseline[..., 1]), "New action changed protected delisting")
    diagnostics = {
        "raw_max_abs_difference": float(raw_gap.max()),
        "raw_exact_same_leaves": int((raw_gap == 0).sum()),
        "raw_leaves_at_or_below_1e_14": int((raw_gap <= 1e-14).sum()),
        "analytically_saturated": bool(force_identity.any()),
        "analytically_saturated_leaves": int(force_identity.sum()),
        "normalized_to_identity_leaves": int((force_identity & (raw_gap > 0)).sum()),
        "normalized_max_abs_difference": float(np.max(raw_gap[force_identity], initial=0.0)),
        "final_max_abs_difference": float(np.max(np.abs(target - baseline))),
        "final_exact_same_leaves": int(np.equal(target, baseline).all(axis=(1, 2)).sum()),
    }
    return target, cap, diagnostics


def _curves(curve, protected, year):
    yr = f"year_{year}"
    selection = _json(curve / yr / "audit/selection.json")
    older_fit = _json(protected / yr / "audit/fit_locked.json")
    require(
        selection["status"] == older_fit["status"] == "passed"
        and selection["selected"] == older_fit["frozen_selected"]
        and older_fit["no_evaluation_labels_opened"],
        "Old candidate selection and protected fit do not match",
    )
    selected = selection["selected"]
    old = load(protected / yr / "private/model.npz")
    old_curve = load(curve / yr / "private/model.npz")
    # Load the two selected methods from the exact full fitted network used upstream.
    net = load(_context(curve, year, -1) / "private/network.npz")
    edges = net["edges"]
    require(
        np.array_equal(edges, old["edges"]) and np.array_equal(edges, old_curve["edges"])
        and np.array_equal(edges, np.arange(30, 30 * (len(edges) + 1), 30)),
        "Mismatched frozen common grid",
    )
    curve_indices = {m: i for i, m in enumerate(old_curve["methods"])}
    net_indices = {m: i for i, m in enumerate(net["methods"])}
    old_indices = {m: i for i, m in enumerate(old["methods"])}
    require(old_indices["Protected_linear"] == 1, "Expected old model index 1 for Protected_linear")
    baseline = old["curves"][1]
    pooled = old["curves"][old_indices["Pooled_AJ"]]
    raw_linear = net["curves"][net_indices[selected["LINEAR"]]].copy()
    raw_er = net["curves"][net_indices[selected["CURVE"]]].copy()
    raw_recent = net["basis"][:, 1].copy()
    for value, model in [(raw_linear, "Linear_curve"), (raw_er, "ER_shared_curve"), (pooled, "Pooled_AJ")]:
        require(
            np.array_equal(value, old_curve["curves"][curve_indices[model]]),
            f"Frozen network regression for {model}",
        )
    old_lambda = next(f["lambda_"] for f in older_fit["fits"] if f["branch"] == "Protected_linear")
    from_pooled, old_cap = recovery_target(pooled, raw_linear)
    require(np.array_equal(baseline, mix(pooled, from_pooled, old_lambda)), "Protected_linear reconstruction")
    require(np.array_equal(baseline[..., 1], pooled[..., 1]), "Protected baseline delisting identity")

    saturated = year == 2024
    if saturated:
        # At the full old step each leaf exactly attains the candidate recovery
        # or uses all survival slack at the last edge. The residual action is zero.
        require(old_lambda == 1.0 and np.array_equal(baseline, from_pooled), "Old linear action did not attain its full feasible step")
        full_candidate = old_cap == 1
        require(
            np.allclose(baseline[full_candidate, :, 2], raw_linear[full_candidate, :, 2], rtol=0, atol=1e-12)
            and np.allclose(baseline[~full_candidate, -1, 0], 0, rtol=0, atol=1e-12),
            "Old full-step proof disagreed with frozen curves or terminal survival slack",
        )
    linear_identity = np.full(len(baseline), saturated, dtype=bool)
    target, target_cap, linear_audit = _protected_action(baseline, raw_linear, linear_identity)
    reuse_recent = np.array_equal(raw_recent, raw_linear)
    require(reuse_recent == (year in (2023, 2025)), "Frozen Recent versus selected Linear relation changed")
    if reuse_recent:
        target_recent, target_cap_recent, recent_audit = target, target_cap, dict(linear_audit)
    else:
        # An exhausted old survival remainder is analytically zero. Compare the
        # new recovery endpoint to 1-D to identify a forbidden increase.
        terminal_excess = raw_recent[:, -1, 2] - (1 - baseline[:, -1, 1])
        recent_identity = saturated & (old_cap < 1) & (terminal_excess > 0)
        target_recent, target_cap_recent, recent_audit = _protected_action(baseline, raw_recent, recent_identity)
        recent_audit["analytic_zero_cap_terminal_excess_min"] = (
            float(terminal_excess[recent_identity].min()) if recent_identity.any() else None
        )
    stored = {
        "B": baseline, "T": target, "raw_L": raw_linear, "raw_ER": raw_er, "Pooled_AJ": pooled,
        "T_recent": target_recent, "raw_recent": raw_recent,
        **{m: old["curves"][old_indices[m]] for m in [
            "Protected_ER_increment", "Protected_linear_increment", "Constrained_ER_increment",
        ]},
        **{m: old_curve["curves"][curve_indices[m]] for m in ["Tuned_ER", "Guarded_ER"]},
    }
    target_audit = {
        "old_protected_linear_lambda": old_lambda,
        "old_cap_one_leaves": int((old_cap == 1).sum()),
        "old_cap_below_one_leaves": int((old_cap < 1).sum()),
        "recent_reuses_linear_cache": bool(reuse_recent),
        "linear": linear_audit, "recent": recent_audit,
    }
    return edges, stored, target_cap, target_cap_recent, selected, target_audit


def _score_with_checks(curves, edges, horizon, time, event, sample):
    """Integrate each actual weekly prediction and compare an independent integrator."""
    pred = np.broadcast_to(curves, (len(horizon), *curves.shape))
    loss = score_curves(pred, edges, horizon, time, event)[0]
    check = direct_loss(pred[sample], edges, horizon[sample], time[sample], event[sample])
    check = np.column_stack([check, check.sum(axis=1)])
    error = float(np.abs(loss[sample] - check).max())
    require(error < SCORE_TOLERANCE, "Independent integrated losses disagreed")
    return loss, error


def _company_mean(a, idx, counts):
    result = np.full((len(counts), a.shape[1]), np.nan)
    valid = counts > 0
    for col in range(a.shape[1]):
        totals = np.bincount(idx, weights=a[:, col], minlength=len(counts))
        result[valid, col] = totals[valid] / counts[valid]
    return result


def _company_evidence(B, T, edges, horizon, time, event, codes, panels, h_values, rng):
    """One leaf, using only its routed recent OOB weeks, with companies as units."""
    company_codes, first, idx = np.unique(codes, return_index=True, return_inverse=True)
    team = panels[first]
    require(np.array_equal(team[idx], panels), "A company was assigned to two panels")
    scorable = horizon > 0
    n_weeks = np.bincount(idx, minlength=len(company_codes))
    n_scored = np.bincount(idx[scorable], minlength=len(company_codes))
    H, time, event = horizon[scorable], time[scorable], event[scorable]
    require(not np.any((event == 0) & (time < H - 1e-8)), "Censoring precedes scored horizon")

    base_data = {"code": company_codes, "panel": team, "n_weeks": n_weeks, "n_weeks_scorable": n_scored}
    if scorable.any():
        widths = np.maximum(0, np.minimum(H[:, None], np.r_[edges[1:], edges[-1]]) - edges)
        # The segment before the first edge has identical initial state [1, 0, 0].
        energy = widths @ np.sum((T - B) ** 2, axis=1)
        values = _company_mean(np.column_stack([H, energy]), idx[scorable], n_scored)
        sample = np.unique(np.r_[0, len(H) - 1, rng.integers(len(H), size=min(6, len(H)))])
        B_loss, max_error = _score_with_checks(B, edges, H, time, event, sample)
    else:
        values = np.full((len(company_codes), 2), np.nan)
        B_loss = np.empty((0, len(STATES)))
        max_error = 0.0
    base_data["horizon_mean"], base_data["action_energy"] = values.T
    base_data["scorable"] = n_scored > 0
    base_data["action_evaluable"] = values[:, 1] > 0
    base_data["nearzero_action"] = base_data["action_evaluable"] & (values[:, 1] <= NEARZERO_ENERGY)
    out = []
    for h in h_values:
        if len(H):
            U = T if h == 1.0 else B + h * (T - B)
            u_loss, error = _score_with_checks(U, edges, H, time, event, sample)
            max_error = max(max_error, error)
        else:
            u_loss = B_loss.copy()
        data = {**base_data, "h": h}
        for prefix, weekly_loss in [("loss_B", B_loss), ("loss_U", u_loss), ("g", B_loss - u_loss)]:
            company_loss = _company_mean(weekly_loss, idx[scorable], n_scored)
            data.update({f"{prefix}_{state}": company_loss[:, i] for i, state in enumerate(STATES)})
        out.append(pd.DataFrame(data))
    return pd.concat(out, ignore_index=True), max_error


def _evidence(forests, train, table, source, cap, recent, curves, edges, h_values, diag):
    B, T = curves["B"], curves["T"]
    X = source["X_B"][train]
    codes = source["groups"][train]
    time, event = source["time"][train], source["event"][train]
    horizon = np.minimum(cap[train], edges[-1])
    unique_codes, ci = np.unique(codes, return_inverse=True)
    recent = recent[train]
    panels = hashed(unique_codes, CFG["shared_panel_key"], 2)[ci]
    rng = np.random.default_rng(20261205)
    results, leaf_checks = [], []
    offset, max_error = 0, 0.0
    for seed, forest in zip(CFG["seeds"], forests, strict=True):
        routes, _, locations = forest.leaf_encoding(X)
        for local, (tree, node) in enumerate(locations):
            leaf = offset + local
            expected = table.iloc[leaf]
            require(
                (leaf, seed, tree, node) == (expected.leaf, expected.seed, expected.tree, expected.node),
                "Frozen leaf IDs out of order",
            )
            oob = forest.bootstrap_counts_[tree, ci] == 0
            routed = np.flatnonzero((routes[:, tree] == local) & recent & oob)
            companies = [np.unique(codes[routed[panels[routed] == panel]]).size for panel in (0, 1)]
            old_counts = diag.loc[leaf, ["panel0_companies", "panel1_companies"]].to_numpy(int)
            require(np.array_equal(companies, old_counts), "Frozen OOB panel counts disagreed")
            metadata = dict(
                leaf=leaf, seed=seed, tree=int(tree), node=int(node),
                candidate_same=bool(np.array_equal(B[leaf], T[leaf])),
            )
            for panel, count in enumerate(companies):
                leaf_checks.append({**metadata, "panel": panel, "n_present": count})
            if len(routed):
                frame, error = _company_evidence(
                    B[leaf], T[leaf], edges, horizon[routed], time[routed], event[routed],
                    codes[routed], panels[routed], h_values, rng,
                )
                max_error = max(max_error, error)
                results.append(frame.assign(**metadata))
        offset += len(locations)
    require(offset == len(B) == len(table), "Frozen leaf count disagreed")
    require(bool(results), "No recent OOB company-weeks in any leaf")
    company = pd.concat(results, ignore_index=True)
    require(not company.duplicated(["leaf", "panel", "code", "h"]).any(), "Duplicate company evidence")
    require((company["g_D"].dropna() == 0).all(), "Action had nonzero delisting gain")

    keys = ["leaf", "panel", "h"]
    gains = [f"g_{state}" for state in STATES]
    all_rows = company.groupby(keys, sort=False)
    eligible = company.loc[company.action_evaluable].groupby(keys, sort=False)
    scorable = company.loc[company.scorable].groupby(keys, sort=False)
    n_all = all_rows.agg(
        n_scorable=("scorable", "sum"), n_action=("action_evaluable", "sum"),
        n_nearzero_action=("nearzero_action", "sum"),
        weeks_present=("n_weeks", "sum"), weeks_scorable=("n_weeks_scorable", "sum"),
    )
    means = eligible[gains].mean().rename(columns={k: k.replace("g_", "mean_") for k in gains})
    stdev = eligible[gains].std(ddof=1).rename(columns={k: k.replace("g_", "std_") for k in gains})
    mean_all = scorable[gains].mean().rename(columns={k: k.replace("g_", "mean_all_") for k in gains})
    mean_energy = eligible.action_energy.mean().rename("mean_action_energy")
    summaries = pd.concat([n_all, means, stdev, mean_all, mean_energy], axis=1).reset_index()
    plan = pd.DataFrame(leaf_checks).merge(pd.DataFrame({"h": h_values}), how="cross")
    panel = plan.merge(summaries, on=keys, how="left", validate="one_to_one")
    for name in n_all:
        panel[name] = panel[name].fillna(0).astype(int)
    panel["n_all"] = panel["n_scorable"]
    panel["evaluable"] = panel.n_action > 0
    panel["noinfo"] = ~panel.evaluable
    panel["exact_zero_mean"] = panel.evaluable & panel.mean_joint.eq(0.0)
    require(
        ((0 <= panel.n_action) & (panel.n_action <= panel.n_scorable)
         & (panel.n_scorable <= panel.n_present)).all()
        and panel.groupby(["leaf", "panel"]).n_action.nunique().max() == 1,
        "Invalid panel-level evaluation counts",
    )
    return company, panel, max_error


def _development(
    curve, protected, y, source, rows, cap, development, train, forests,
    edges, curves, table, target_cap, target_cap_recent,
):
    routes = route_forests(forests, source["X_B"][development])
    test_old = load(protected / f"year_{y}/private/test_routes.npz")
    test_curve = load(curve / f"year_{y}/private/test_routes.npz")
    require(
        np.array_equal(test_old["routes"], test_curve["routes"])
        and np.array_equal(test_old["row_ids"].astype(str), test_curve["row_ids"].astype(str)),
        "Protected and ER curve evaluation route archives disagreed",
    )
    for route_matrix in (routes, test_old["routes"]):
        require(
            route_matrix.shape[1] == 96
            and ((0 <= route_matrix) & (route_matrix < len(table))).all()
            and np.all(table.seed.to_numpy()[route_matrix] == np.repeat(CFG["seeds"], 32))
            and np.all(table.tree.to_numpy()[route_matrix] == np.tile(np.arange(32), 3)),
            "Frozen prediction tree column did not match leaf source coordinates",
        )
    development_inputs = dict(
        routes=routes, row_ids=rows.loc[development, "row_id"].to_numpy(str),
        codes=source["groups"][development].astype(str),
        horizon=np.minimum(cap[development], edges[-1]), time=source["time"][development],
        event=source["event"][development],
    )
    require(np.all(development_inputs["horizon"] > 0), "Nonpositive development horizon")
    expected = pd.read_csv(protected / f"year_{y}/results/old_acceptance_retrospective.csv")
    lookup = expected.pivot(index="method", columns="state", values="IBS").loc[:, STATES]
    max_score_error = 0.0
    for name in ("Pooled_AJ", "Protected_linear", "Protected_ER_increment", "Protected_linear_increment"):
        C = curves["B"] if name == "Protected_linear" else curves[name]
        predictions = forest_predict(C, routes)
        h, t, j = (development_inputs[k] for k in ("horizon", "time", "event"))
        weekly = score_curves(predictions, edges, h, t, j)[0]
        score = pd.DataFrame(weekly).groupby(development_inputs["codes"]).mean().mean().to_numpy()
        error = float(np.abs(score - lookup.loc[name].to_numpy()).max())
        max_score_error = max(max_score_error, error)
        require(error < SCORE_TOLERANCE, f"Old development ABI/score regression: {name}")
        require(
            expected.loc[expected.method.eq(name), "companies"].eq(len(np.unique(development_inputs["codes"]))).all(),
            f"Old development company-count mismatch: {name}",
        )
    pack = {
        **development_inputs, "edges": edges, "X_reference": source["X_B"][train],
        "leaf_seed": table.seed.to_numpy(int), "leaf_tree": table.tree.to_numpy(int),
        "leaf_node": table.node.to_numpy(int), "target_cap": target_cap,
        "target_cap_recent": target_cap_recent, **curves,
    }
    return pack, max_score_error, len(test_old["row_ids"])


def _summary(year, panel):
    data = panel.assign(
        year=year,
        no_companies=panel.n_present.eq(0),
        no_scorable=panel.n_scorable.eq(0),
        has_scorable_no_direction=panel.n_scorable.gt(0) & panel.n_action.eq(0),
    )
    return data.groupby(["year", "direction", "panel", "h"], as_index=False).agg(
        leaf_panels=("leaf", "size"), candidate_same=("candidate_same", "sum"),
        no_companies=("no_companies", "sum"), no_scorable=("no_scorable", "sum"),
        has_scorable_no_direction=("has_scorable_no_direction", "sum"),
        evaluable=("evaluable", "sum"), noinfo=("noinfo", "sum"),
        exact_zero_mean=("exact_zero_mean", "sum"),
        company_leaf_appearances_present=("n_present", "sum"),
        company_leaf_appearances_scorable=("n_scorable", "sum"),
        company_leaf_appearances_evaluable=("n_action", "sum"),
        company_leaf_appearances_nearzero=("n_nearzero_action", "sum"),
        panel_mean_g_S=("mean_S", "mean"), panel_mean_g_D=("mean_D", "mean"),
        panel_mean_g_R=("mean_R", "mean"), panel_mean_g_joint=("mean_joint", "mean"),
    )


def build_year(v1, curve_run, protected_run, out, year, h_values=DEFAULT_H):
    """Build one new year directory and return a mapping of archive/report paths."""
    v1, curve, protected, out = (Path(p).resolve() for p in (v1, curve_run, protected_run, out))
    require(year in EXPECTED_SPLIT, f"Unsupported frozen deployment year {year}")
    require(not out.exists(), f"Output directory already exists: {out}")
    require(
        all(out != root and root not in out.parents for root in (v1, curve, protected)),
        "Output must be outside the frozen inputs",
    )
    h_values = tuple(float(h) for h in h_values)
    require(
        h_values and all(0 < h <= 1 for h in h_values) and len(set(h_values)) == len(h_values),
        "Action h values must be unique and lie in (0,1]",
    )
    roots, input_hashes, receipts = _freeze_inputs(v1, curve, protected, year)
    source, rows, cap = inputs(v1, year)
    require(not rows.row_id.duplicated().any(), "Duplicate training row IDs")
    require(np.isfinite(cap).all() and (cap >= 0).all(), "Invalid calendar follow-up cap")
    require(np.isfinite(source["weight"]).all() and (source["weight"] > 0).all(), "Invalid frozen weekly weights")
    firms = groups(rows, year)
    lineage = _role_lineage(curve, firms, year)
    lookup = firms.set_index("code")
    row_roles = rows.code.map(lookup.role).to_numpy()
    row_folds = rows.code.map(lookup.fold).to_numpy()
    recent = rows.entry_year.to_numpy() >= year - 3
    development = row_roles == "certify"
    splits = (firms.role.eq("train") & firms.recent, firms.role.eq("tune"), firms.role.eq("certify"))
    expected_split = tuple(int(mask.sum()) for mask in splits)
    saved_split = pd.read_csv(curve / "compare/split_summary.csv").set_index("year").loc[year]
    require(
        expected_split == EXPECTED_SPLIT[year]
        and expected_split == tuple(saved_split[["recent_train_companies", "tune_companies", "certify_companies"]]),
        "Frozen predeployment company split changed",
    )
    full = _context(curve, year, -1)
    forests, train, _ = _audit_context(full, -1, source, rows, row_roles, row_folds, recent, firms)
    checked = np.zeros(len(rows), dtype=int)
    oof = []
    for fold in range(CFG["crossfit_folds"]):
        _, mask, record = _audit_context(
            _context(curve, year, fold), fold, source, rows, row_roles, row_folds, recent, firms,
        )
        checked += mask
        oof.append(record)
    require(np.array_equal(checked, train & recent), "OOF repeated or omitted held validation rows")

    edges, curves, target_cap, target_cap_recent, selected, target_audit = _curves(curve, protected, year)
    grid_audit = _audit_grid_support(forests, source, train, edges)
    table = pd.read_csv(full / "private/leaves.csv")
    position = int(selected["CURVE"].split("_")[1])
    diag = pd.read_parquet(
        full / "private/evidence_diagnostics.parquet",
        columns=["leaf", "param", "panel0_companies", "panel1_companies"],
        filters=[("param", "==", position)],
    ).set_index("leaf")
    require(diag.index.is_unique and set(diag.index) == set(table.leaf), "Panel-count diagnostic alignment")
    company_linear, panel_linear, error = _evidence(
        forests, train, table, source, cap, recent, curves, edges, h_values, diag,
    )
    if target_audit["recent_reuses_linear_cache"]:
        company_recent, panel_recent = company_linear, panel_linear
    else:
        company_recent, panel_recent, recent_error = _evidence(
            forests, train, table, source, cap, recent, {"B": curves["B"], "T": curves["T_recent"]},
            edges, h_values, diag,
        )
        error = max(error, recent_error)
    company = pd.concat([
        company_linear.assign(direction="linear"), company_recent.assign(direction="recent"),
    ], ignore_index=True)
    panel = pd.concat([
        panel_linear.assign(direction="linear"), panel_recent.assign(direction="recent"),
    ], ignore_index=True)
    require(set(company.code).isdisjoint(source["groups"][development]), "Development outcome in leaf panels")
    require(set(company.code).isdisjoint(source["groups"][row_roles == "tune"]), "Tune outcome in leaf panels")
    pack, historical_error, route_count = _development(
        curve, protected, year, source, rows, cap, development, train, forests,
        edges, curves, table, target_cap, target_cap_recent,
    )
    previous = _json(protected / "audit/final_verification.json")
    previous_compare = _json(protected / "compare/comparison_check.json")
    require(
        previous["status"] == previous_compare["status"] == "passed"
        and previous["forests_trained"] == 0 and previous_compare["all_weeks"] == 8812,
        "Previous protected evaluation archive failed regression",
    )
    artifacts = {
        "development": "private/development.npz",
        "leaf_company_gains": "private/leaf_company_gains.parquet",
        "leaf_panel_gains": "private/leaf_panel_gains.parquet",
        "summary": "results/panel_gain_summary.csv",
        "audit": "audit/data_adapter.json",
        "oof_audit": "audit/oof_role_route_audit.csv",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f".{out.name}.", dir=out.parent) as temp:
        staged = Path(temp) / out.name
        staged.mkdir(mode=0o700)
        for folder in ("private", "audit", "results"):
            (staged / folder).mkdir(mode=0o700 if folder == "private" else 0o755)
        np.savez_compressed(staged / artifacts["development"], **pack)
        company.to_parquet(staged / artifacts["leaf_company_gains"], index=False)
        panel.to_parquet(staged / artifacts["leaf_panel_gains"], index=False)
        _summary(year, panel).to_csv(staged / artifacts["summary"], index=False)
        pd.DataFrame(oof).assign(year=year).to_csv(staged / artifacts["oof_audit"], index=False)
        _check_inputs_unchanged(roots, input_hashes)
        js(staged / "private/input_hashes.json", {"unchanged": True, "records": input_hashes})
        js(staged / artifacts["audit"], {
            "status": "passed", "year": year, "h_values": h_values, "old_selection": selected,
            "target_directions": target_audit,
            "old_certify_role_used_for_new_development": True,
            "old_certify_retroactively_viewed": True,
            "old_tune_fitted_B": True, "old_oof_train_scores_used_for_new_validation": False,
            "old_oof_global_selection_depended_on_held_labels": True,
            "old_oof_held_excluded_from_fixed_fold_forests": True,
            "panel_companies_may_have_participated_in_old_global_candidate_selection": True,
            "panel_hash_key": CFG["shared_panel_key"], "old_r_did_not_close_action_panels": True,
            "panel_counts_match_old_r_independent_raw_oob_counts": True,
            "recent_train_companies": expected_split[0], "tune_companies": expected_split[1],
            "development_companies": expected_split[2], "development_weeks": len(pack["row_ids"]),
            "train_reference_weeks": len(pack["X_reference"]),
            "support_days": float(edges[-1]), "leaf_count": len(curves["B"]),
            "observability_grid": grid_audit,
            "development_horizon_min_days": float(pack["horizon"].min()),
            "development_horizon_max_days": float(pack["horizon"].max()),
            "development_weeks_at_or_before_first_edge": int((pack["horizon"] <= edges[0]).sum()),
            "leaf_company_rows": len(company), "leaf_panel_rows": len(panel),
            "leaf_company_rows_per_direction": company.groupby("direction").size().to_dict(),
            "leaf_panel_rows_per_direction": panel.groupby("direction").size().to_dict(),
            "exact_candidate_same_leaves": int(
                np.equal(curves["B"], curves["T"]).all(axis=(1, 2)).sum()
            ),
            "nearzero_energy_diagnostic_threshold": NEARZERO_ENERGY,
            "independent_direct_loss_max_error": error,
            "old_certify_aggregate_score_max_error": historical_error,
            "old_evaluation_routes_agree": True, "old_evaluation_weeks": route_count,
            "test_labels_opened": False, "forests_trained": 0,
            "historical_receipts": receipts, "input_files_checked_before_after": len(input_hashes),
            "cross_year_only_role_inputs": len(EXPECTED_SPLIT) - 1,
            "same_year_input_files_checked": len(input_hashes) - (len(EXPECTED_SPLIT) - 1),
            "frozen_forests_loaded": len(CFG["seeds"]) * (1 + CFG["crossfit_folds"]),
            "cross_year_role_lineage": lineage,
            "input_fingerprint": _fingerprint(input_hashes), "inputs_unchanged": True,
        })
        require(not out.exists(), f"Output directory already exists: {out}")
        staged.rename(out)
    return {name: out / relative for name, relative in artifacts.items()}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--v1", type=Path, required=True)
    parser.add_argument("--curve-run", type=Path, required=True)
    parser.add_argument("--protected-run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--year", type=int, required=True)
    args = parser.parse_args()
    artifacts = build_year(args.v1, args.curve_run, args.protected_run, args.out, args.year)
    print(json.dumps({name: str(path) for name, path in artifacts.items()}, ensure_ascii=False))
