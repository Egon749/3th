"""Supplemental post-lock action-panel counts and route exposure."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

if __package__:
    from . import evaluate as outer
else:
    import evaluate as outer


SAME_PARAMETER_PAIRS = (
    ("Canonical_ER", "Canonical_Strict"),
    ("Canonical_Old_ER", "Canonical_Old_Strict"),
    ("Recent_Canonical_ER", "Recent_Canonical_Strict"),
    ("E_ER", "Strict_at_E"),
    ("ER_at_Strict", "D_Strict"),
    ("E_Strong", "Strict_at_EStrong"),
)
COUNT_COLUMNS = {
    "present": ("n_present0", "n_present1"),
    "scorable": ("n_scorable0", "n_scorable1"),
    "action_evaluable": ("n0", "n1"),
}
FLAG_COLUMNS = {
    "active": ("active0", "active1"),
    "neutral": ("neutral0", "neutral1"),
    "informative": ("informative0", "informative1"),
    "rule": ("rule_uses_evidence", "rule_disabled", "candidate_same"),
}
SUMMARY_COLUMNS = (
    "year", "method", "direction", "selected_h", "dimension", "category",
    "leaves", "total_leaves", "leaf_share", "routed_paths", "total_paths",
    "week_equal_path_share", "routed_weeks", "total_weeks",
)


def _route_archive(path, leaves):
    if path is None:
        return None
    archive = outer.load(path)
    routes = archive["routes"]
    row_ids = archive["row_ids"]
    outer._require(
        routes.shape == (len(row_ids), 96)
        and row_ids.ndim == 1 and len(np.unique(row_ids)) == len(row_ids)
        and np.issubdtype(routes.dtype, np.integer)
        and ((0 <= routes) & (routes < leaves)).all(),
        "Invalid fixed route archive for the state diagnostic.",
    )
    return routes


def _state_arrays(panel, model_gate, curve, base, method):
    counts = {}
    for name, columns in COUNT_COLUMNS.items():
        raw = panel[list(columns)].to_numpy(float)
        outer._require(
            np.isfinite(raw).all() and (raw >= 0).all() and np.equal(raw, np.floor(raw)).all(),
            f"Invalid raw {name} counts for {method}.",
        )
        counts[name] = raw.astype(int)
    present, scorable, action = [counts[name] for name in COUNT_COLUMNS]
    outer._require(
        ((action <= scorable) & (scorable <= present)).all(),
        f"Nested raw counts disagree for {method}.",
    )
    flags = {}
    for name, columns in FLAG_COLUMNS.items():
        values = panel[list(columns)].to_numpy()
        outer._require(np.isin(values, [False, True]).all(), f"Invalid {name} flags for {method}.")
        flags[name] = values.astype(bool)
    active, neutral, informative = [flags[name] for name in ("active", "neutral", "informative")]
    uses_rule, disabled, same = flags["rule"].T
    expected_active = (action > 0) & (uses_rule & ~disabled & ~same)[:, None]
    outer._require(
        np.array_equal(active, expected_active) and np.array_equal(neutral | informative, active)
        and not (neutral & informative).any(),
        f"Raw, active, neutral and informative states disagree for {method}.",
    )
    gate = panel.gate.to_numpy(float)
    outer._require(
        np.array_equal(gate, model_gate) and np.isfinite(gate).all()
        and ((0 <= gate) & (gate <= 1)).all() and np.isfinite(curve).all(),
        f"Invalid gate or curve for {method}.",
    )
    updated = (curve != base).any(axis=(1, 2))
    positive_gate = gate > 0
    outer._require(
        not (updated & (same | ~positive_gate)).any()
        and not (disabled & uses_rule & positive_gate).any(),
        f"A disabled, zero-gate or identical-candidate leaf updates the curve for {method}.",
    )
    return counts, flags, updated, positive_gate


def _dimensions(counts, flags, updated, positive_gate):
    raw_panels = {name: (values > 0).sum(axis=1) for name, values in counts.items()}
    effective_panels = {name: flags[name].sum(axis=1) for name in ("active", "neutral", "informative")}
    uses_rule, disabled, same = flags["rule"].T
    rule_state = np.select(
        (
            ~uses_rule, disabled, same, effective_panels["active"] == 0,
            effective_panels["informative"] == 0, effective_panels["informative"] == 1,
        ),
        (
            "fixed_policy", "disabled_rule", "candidate_same", "no_active_panel",
            "all_active_neutral", "one_informative_panel",
        ),
        default="two_informative_panels",
    )
    gate_status = np.select(
        (updated, positive_gate), ("positive_gate_updated", "positive_gate_unchanged"),
        default="zero_gate_unchanged",
    )
    result = {
        "all": (np.full(len(same), "all"), ("all",)),
        **{f"{name}_panels": (counts, (0, 1, 2)) for name, counts in raw_panels.items()},
        **{f"{name}_panels": (counts, (0, 1, 2)) for name, counts in effective_panels.items()},
        "rule_uses_evidence": (uses_rule.astype(int), (0, 1)),
        "rule_disabled": (disabled.astype(int), (0, 1)),
        "candidate_same": (same.astype(int), (0, 1)),
        "positive_gate": (positive_gate.astype(int), (0, 1)),
        "actual_curve_update": (updated.astype(int), (0, 1)),
        "gate_and_update": (
            gate_status, ("zero_gate_unchanged", "positive_gate_unchanged", "positive_gate_updated")
        ),
        "rule_state": (
            rule_state, (
                "fixed_policy", "disabled_rule", "candidate_same", "no_active_panel",
                "all_active_neutral", "one_informative_panel", "two_informative_panels",
            ),
        ),
    }
    for flag in ("active", "neutral", "informative"):
        for panel in (0, 1):
            result[f"panel{panel}_{flag}"] = (flags[flag][:, panel].astype(int), (0, 1))
    for name, values in counts.items():
        for panel in (0, 1):
            result[f"panel{panel}_n_{name}"] = (values[:, panel], np.unique(values[:, panel]))
    for num_present in (0, 1, 2):
        for num_action in range(num_present + 1):
            category = f"present_{num_present}_action_evaluable_{num_action}"
            result[category] = (
                ((raw_panels["present"] == num_present)
                 & (raw_panels["action_evaluable"] == num_action)).astype(int), (1,),
            )
    return result


def _summarize(meta, dims, routes):
    result = []
    for name, (values, categories) in dims.items():
        on_paths = values[routes] if routes is not None else None
        for category in categories:
            leaf_count = int(np.count_nonzero(values == category))
            row = {
                **meta, "dimension": name, "category": str(category),
                "leaves": leaf_count, "total_leaves": len(values), "leaf_share": leaf_count / len(values),
            }
            if on_paths is not None:
                matched = on_paths == category
                n_paths = int(np.count_nonzero(matched))
                row.update(
                    routed_paths=n_paths, total_paths=on_paths.size,
                    week_equal_path_share=(n_paths / on_paths.size if on_paths.size else None),
                    routed_weeks=int(matched.any(axis=1).sum()), total_weeks=len(on_paths),
                )
            result.append(row)
    return result


def _same_parameter_checks(method_state, model, method_indices, routes):
    checks = []
    for er, strict in SAME_PARAMETER_PAIRS:
        if er not in method_state or strict not in method_state:
            continue
        left_idx, right_idx = method_indices[er], method_indices[strict]
        active, er_gate = method_state[er]
        strict_active, strict_gate = method_state[strict]
        outer._require(
            np.array_equal(active, strict_active)
            and model["direction"][left_idx] == model["direction"][right_idx]
            and model["h"][left_idx] == model["h"][right_idx],
            f"Mismatched action or rule states for the same-parameter pair {er}, {strict}.",
        )
        low_activity = active.sum(axis=1) <= 1
        max_error = outer._max_error(er_gate[low_activity], strict_gate[low_activity])
        outer._require(
            max_error < outer.PROBABILITY_TOLERANCE,
            f"The matched composition pair differs with at most one active panel: {er}, {strict}.",
        )
        changed = np.abs(er_gate - strict_gate) >= outer.PROBABILITY_TOLERANCE
        checks.append({
            "er": er, "strict": strict, "direction": str(model["direction"][left_idx]),
            "at_most_one_active_leaves": int(low_activity.sum()),
            "max_gate_difference_at_most_one_active": max_error,
            "two_active_leaves": int((~low_activity).sum()),
            "leaves_with_gate_difference_at_threshold": int(changed.sum()),
            "paths_with_gate_difference_at_threshold": int(changed[routes].sum()) if routes is not None else None,
        })
    return checks


def _publish(pairs):
    """Publish new paths exclusively and put the audit receipt last."""
    published = []
    try:
        for source, target in pairs:
            target.hardlink_to(source)
            published.append((source, target))
    except OSError:
        for source, target in reversed(published):
            if target.exists() and target.samefile(source):
                target.unlink()
        raise


def run_year(root, year):
    """Read locked model metadata and optionally the fixed routes without outer labels."""
    year = int(year)
    out = Path(root) / f"year_{year}"
    lock, lock_hash = outer._verify_lock(out, year)
    csv_target = out / "results/rule_state_summary.csv"
    audit_target = out / "audit/rule_states.json"
    for path in (csv_target, audit_target):
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)

    inputs = {
        "model": out / "private/model.npz",
        "gate_diagnostics": out / "private/gate_diagnostics.parquet",
    }
    route_path = out / "private/test_routes.npz"
    if route_path.is_file():
        inputs["routes"] = route_path
    input_hashes = {key: outer.digest(path) for key, path in inputs.items()}
    outer._require(
        input_hashes["model"] == lock["years"][str(year)]["model_sha256"],
        "The model hash changed after lock verification.",
    )
    model = outer.load(inputs["model"])
    indices = {method: i for i, method in enumerate(model["methods"].tolist())}
    outer._require(len(indices) == len(model["methods"]) and outer.BASE in indices, "Invalid method list.")
    base = model["curves"][indices[outer.BASE]]
    routes = _route_archive(inputs.get("routes"), len(base))
    diag = pd.read_parquet(inputs["gate_diagnostics"])
    reported = {
        method for method, report, direction in zip(
            model["methods"], model["report_method"], model["direction"], strict=True
        ) if report and direction in ("linear", "recent")
    }
    outer._require(
        set(diag.method) == reported and bool(reported) and not diag.duplicated(["method", "leaf"]).any(),
        "Gate diagnostics do not cover the reported current-direction methods exactly.",
    )

    records, method_state = [], {}
    for method, panel in diag.groupby("method", sort=True):
        index = indices[method]
        panel = panel.sort_values("leaf")
        outer._require(
            np.array_equal(panel.leaf, np.arange(len(base))) and model["same_action"][index],
            f"Invalid leaf IDs or direction for {method}.",
        )
        gate, curve = model["leaf_gate"][index], model["curves"][index]
        counts, flags, updated, positive = _state_arrays(panel, gate, curve, base, method)
        meta = {
            "year": year, "method": method, "direction": str(model["direction"][index]),
            "selected_h": float(model["h"][index]),
        }
        records.extend(_summarize(meta, _dimensions(counts, flags, updated, positive), routes))
        method_state[method] = flags["active"], gate

    pair_checks = _same_parameter_checks(method_state, model, indices, routes)
    with TemporaryDirectory(prefix=".rule-states-", dir=out) as temp:
        csv_file = Path(temp) / csv_target.name
        audit_file = Path(temp) / audit_target.name
        pd.DataFrame(records, columns=SUMMARY_COLUMNS).to_csv(csv_file, index=False)
        _, end_lock_hash = outer._verify_lock(out, year)
        outer._require(
            end_lock_hash == lock_hash
            and all(outer.digest(path) == input_hashes[key] for key, path in inputs.items()),
            "A diagnostic input or the all-year lock changed.",
        )
        audit = {
            "status": "passed", "year": year, "selection_lock_sha256": lock_hash,
            "input_sha256": input_hashes, "inputs_unchanged": True,
            "reported_current_direction_methods": sorted(reported),
            "route_archive_available": routes is not None,
            "route_weeks": len(routes) if routes is not None else None,
            "route_path_weighting": "equal trees within week and equal weeks",
            "route_population": "all routed weeks; no outcomes or maturity restriction",
            "company_equal_route_shares_in_existing_support_diagnostics": True,
            "old_support_selected_active_panels": "raw action-evaluable panels",
            "rule_active": "selector active0/active1 after candidate/rule applicability",
            "neutral": "active panel with zero signed evidence",
            "informative": "active panel with nonzero signed evidence",
            "actual_curve_update": "at least one locked leaf state differs exactly from B_Base",
            "shared_B_T_and_forest_across_panels": True,
            "panel_statistical_independence_established": False,
            "outer_labels_read": False, "outer_scores_read": False, "model_selection_changed": False,
            "matched_same_parameter_checks": pair_checks,
            "results_sha256": outer.digest(csv_file),
        }
        outer.js(audit_file, audit)
        _publish(((csv_file, csv_target), (audit_file, audit_target)))
    print("RULE STATES PASSED", year, len(reported), "methods", flush=True)
    return audit


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--year", type=int, required=True)
    args = parser.parse_args()
    run_year(args.run, args.year)
