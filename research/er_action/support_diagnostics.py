"""Post-lock company-level transport and attribution for the frozen action."""

from argparse import ArgumentParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.stats import rankdata

if __package__:
    from . import evaluate as outer
else:
    import evaluate as outer


CORE = ("E_Strong", "D_Strong", "E_ER", "D_Pooled", "B_Global_h025")
PAIRED = {"E_Strong": "D_Strong", "D_Strong": "E_Strong", "E_ER": "D_Pooled", "D_Pooled": "E_ER"}
GLOBAL = "B_Global_h025"
FIXED_H = 0.25
BINS = ("zero", "(0,.1]", "(.1,.25]", "(.25,.5]", "(.5,.75]", "(.75,1]")
BIN_ENDS = (0.0, 0.1, 0.25, 0.5, 0.75, 1.0)
STATES = tuple(outer.STATES)
STATES_COLUMNS = [f"IBS_{state}" for state in STATES]
PROTOCOL_PATH = Path(__file__).with_name("protocol.json")
PROTOCOL = json.loads(PROTOCOL_PATH.read_text())
TOL = float(PROTOCOL["score_tolerance"])
BOOTSTRAP_REPS = int(PROTOCOL["bootstrap_reps"])
BOOTSTRAP_SEED = int(PROTOCOL["bootstrap_seed"])


def _bin(support):
    outer._require(
        np.isfinite(support).all() and ((0 <= support) & (support <= 1)).all(),
        "Expected finite support between 0 and 1.",
    )
    return np.searchsorted(BIN_ENDS, support, side="left")


def _read_scores(private, year, method, rows, windows):
    data = pd.read_parquet(
        private / f"scores_{year}_{method}.parquet",
        columns=["row_id", "code", "months", "h_days", *STATES_COLUMNS],
    )
    result = {}
    for months, (ix, days, _) in windows.items():
        window = data.loc[data.months.eq(months)]
        expected = rows.iloc[ix]
        outer._require(
            np.array_equal(window.row_id.to_numpy(str), expected.row_id.to_numpy(str))
            and np.array_equal(window.code.to_numpy(str), expected.code.to_numpy(str))
            and np.array_equal(window.h_days.to_numpy(float), days),
            f"Frozen {method} score rows or horizons differ at {months} months.",
        )
        result[months] = window[STATES_COLUMNS].to_numpy(float)
    outer._require(
        len(data) == sum(map(len, result.values()))
        and all(np.isfinite(x).all() for x in result.values()),
        f"Unexpected window or nonfinite score for {method}.",
    )
    return result


def _panel_metadata(private, cache, n_leaves):
    panel = pd.read_parquet(
        cache / "private/leaf_panel_gains.parquet",
        columns=["leaf", "panel", "n_present", "n_scorable", "n_action", "mean_joint"],
        filters=[("direction", "==", "linear"), ("h", "==", FIXED_H)],
    )
    leaves = np.arange(n_leaves)
    fixed = panel.pivot(index="leaf", columns="panel")
    outer._require(
        np.array_equal(fixed.index, leaves)
        and {int(x) for x in fixed.columns.get_level_values("panel")} == {0, 1},
        "Invalid leaf or panel identifiers in the development support cache.",
    )
    counts = {col: fixed[col][[0, 1]].to_numpy(int) for col in ("n_present", "n_scorable", "n_action")}
    outer._require(
        ((0 <= counts["n_action"]) & (counts["n_action"] <= counts["n_scorable"])
         & (counts["n_scorable"] <= counts["n_present"])).all(),
        "Invalid recent out-of-bag panel counts.",
    )
    diagnostics = pd.read_parquet(private / "gate_diagnostics.parquet")
    outer._require(
        not diagnostics.duplicated(["method", "leaf"]).any(),
        "Gate diagnostics repeat a method and leaf.",
    )
    return counts, fixed["mean_joint"][[0, 1]].to_numpy(float), diagnostics


def _method_panels(method, gate, counts, mean_fixed, diagnostics):
    leaves = np.arange(len(gate))
    fixed_n = counts["n_action"]
    if method == GLOBAL:
        # These panels describe support around the fixed global action, which fits no gate.
        n, mean = fixed_n, mean_fixed
        neutral = np.where(n > 0, mean == 0, True)
        disagreement = np.where((n > 0).all(axis=1), np.abs(mean[:, 0] - mean[:, 1]), 0.0)
        conflict = np.full(len(gate), np.nan)
        pooled = np.divide(
            np.sum(n * np.nan_to_num(mean), axis=1), n.sum(axis=1),
            out=np.full(len(gate), np.nan), where=n.sum(axis=1) > 0,
        )
    else:
        selected = diagnostics.loc[diagnostics.method.eq(method)].sort_values("leaf")
        outer._require(
            np.array_equal(selected.leaf, leaves) and np.array_equal(selected.gate, gate),
            f"Saved gate diagnostics do not match the locked leaves for {method}.",
        )
        n = selected[["n0", "n1"]].to_numpy(int)
        mean = selected[["mu0", "mu1"]].to_numpy(float)
        neutral = selected[["neutral0", "neutral1"]].to_numpy(bool)
        disagreement = selected.disagreement.to_numpy(float)
        conflict = selected.conflict.to_numpy(float)
        pooled = np.where(n.sum(axis=1) > 0, selected.mean_pooled.to_numpy(float), np.nan)
        outer._require(
            ((0 <= n) & (n <= fixed_n)).all() and np.isfinite(mean[n > 0]).all(),
            f"Invalid selected panel counts or gains for {method}.",
        )
    both = (n > 0).all(axis=1)
    signs = np.sign(mean)
    agreement = np.select(
        (
            ~both,
            (signs == 0).any(axis=1),
            signs[:, 0] != signs[:, 1],
            (signs > 0).all(axis=1),
        ),
        ("fewer_than_two", "one_or_both_zero", "opposite_signs", "both_positive"),
        default="both_negative",
    )
    dimensions = {
        "present_panels": ((counts["n_present"] > 0).sum(axis=1), (0, 1, 2)),
        "scorable_panels": ((counts["n_scorable"] > 0).sum(axis=1), (0, 1, 2)),
        "action_evaluable_panels": ((fixed_n > 0).sum(axis=1), (0, 1, 2)),
        "selected_active_panels": ((n > 0).sum(axis=1), (0, 1, 2)),
        "neutral_panels": (neutral.sum(axis=1), (0, 1, 2)),
        "nonzero_disagreement": ((disagreement > 0).astype(int), (0, 1)),
        "conflict": (
            np.where(np.isnan(conflict), "unavailable", np.where(conflict > 0, "positive", "zero")),
            ("unavailable", "positive", "zero"),
        ),
        "agreement": (
            agreement, ("fewer_than_two", "one_or_both_zero", "opposite_signs", "both_positive", "both_negative")
        ),
    }
    return dimensions, {
        "n0": n[:, 0], "n1": n[:, 1],
        "n0_action_evaluable": fixed_n[:, 0], "n1_action_evaluable": fixed_n[:, 1],
        "mean_pooled": pooled, "disagreement": disagreement, "conflict": conflict,
    }


def _company_mean(values, company_index, n_companies, mask=None):
    """Average matching rows within each company, leaving unsupported means empty."""
    values = np.asarray(values)
    if mask is not None:
        company_index, values = company_index[mask], values[mask]
    counts = np.bincount(company_index, minlength=n_companies)
    totals = np.column_stack([
        np.bincount(company_index, weights=col, minlength=n_companies) for col in values.T
    ])
    return np.divide(
        totals, counts[:, None], out=np.full(totals.shape, np.nan), where=counts[:, None] > 0,
    )


def _with_joint(values):
    return np.concatenate([values, values.sum(axis=-1, keepdims=True)], axis=-1)


def _company_frame(codes, weeks, metrics):
    return pd.DataFrame({
        "code": codes, "weeks": weeks, **{
            f"{key}_{state}": arr[:, k]
            for key, arr in metrics.items()
            for k, state in enumerate(STATES)
        },
    })


def _mean(values):
    return float(np.mean(values)) if len(values) else np.nan


def _company_gain(meta, company, rng):
    results = []
    labels = _bin(company.gate.to_numpy())
    for index, label in enumerate(("all", *BINS), start=-1):
        group = company if index == -1 else company.iloc[np.flatnonzero(labels == index)]
        n = len(group)
        keys = [col for col in group if col.startswith(("gain_", "paired_gain_"))]
        values = group[keys].to_numpy(float)
        bounds = np.full((2, len(keys)), np.nan)
        if n >= 2 and meta["months"] >= 0:
            draws = rng.integers(n, size=(BOOTSTRAP_REPS, n))
            bounds = np.percentile(values[draws].mean(axis=1), (2.5, 97.5), axis=0)
        panel = {
            **meta, "company_support_bin": label, "companies": n, "weeks": int(group.weeks.sum()),
            "paths": int(group.weeks.sum() * meta["trees"]), "mean_gate": _mean(group.gate),
            "mean_positive_gate_path_fraction": _mean(group.positive_gate_path_fraction),
            "mean_updated_path_fraction": _mean(group.updated_path_fraction),
        }
        for k, key in enumerate(keys):
            metric, state = key.rsplit("_", 1)
            results.append({
                **panel, "metric": metric, "state": state, "gain": _mean(values[:, k]),
                "ci_low": bounds[0, k], "ci_high": bounds[1, k],
            })
    return results


def _prefix(values, edges):
    cumulative = np.cumsum(values[:, :-1] * np.diff(edges)[None, :, None], axis=1)
    return np.concatenate([np.zeros_like(values[:, :1]), cumulative], axis=1)


def _path_integral(values, prefix, edges, routes, stop):
    at = np.maximum(np.searchsorted(edges, stop, side="right") - 1, 0)
    elapsed = np.maximum(stop - edges[at], 0.0)
    return prefix[routes, at[:, None]] + elapsed[:, None, None] * values[routes, at[:, None]]


def _local_gain(base, update, edges, route, days, time, event):
    """Exact within-leaf gain of the common fixed step, independent of selected gate."""
    delta = update - base
    polynomial = delta * (2 * base + delta)
    delta_prefix, polynomial_prefix = _prefix(delta, edges), _prefix(polynomial, edges)
    event_boundary = np.where(event > 0, np.minimum(time, days), days)
    loss_change = _path_integral(polynomial, polynomial_prefix, edges, route, days)
    delta_total = _path_integral(delta, delta_prefix, edges, route, days)
    delta_before = _path_integral(delta, delta_prefix, edges, route, event_boundary)
    loss_change[..., 0] -= 2 * delta_before[..., 0]
    for state in (1, 2):
        loss_change[..., state] -= 2 * (delta_total[..., state] - delta_before[..., state]) * (
            event[:, None] == state
        )
    gains = _with_joint(-loss_change / days[:, None, None])
    sample_week = np.unique(np.linspace(0, len(route) - 1, min(31, len(route)), dtype=int))
    sample_tree = (sample_week * 17) % route.shape[1]
    sample_leaf = route[sample_week, sample_tree]
    args = (edges, days[sample_week], time[sample_week], event[sample_week])
    independent = outer.score_curves(base[sample_leaf], *args)[0] - outer.score_curves(
        update[sample_leaf], *args
    )[0]
    error = outer._max_error(gains[sample_week, sample_tree], independent)
    outer._require(error < TOL, "Leaf-local integration failed its direct score check.")
    return gains, error


def _interval_weights(edges, days, time, event):
    """Return segment widths and exact duration in each truth state, divided by each horizon."""
    right = np.r_[edges[1:], edges[-1]]
    widths = np.maximum(np.minimum(days[:, None], right) - edges, 0.0) / days[:, None]
    event_boundary = np.where(event > 0, np.minimum(time, days), days)
    event_free = np.maximum(np.minimum(event_boundary[:, None], right) - edges, 0.0) / days[:, None]
    after = widths - event_free
    truth = np.stack([
        event_free,
        after * (event[:, None] == 1),
        after * (event[:, None] == 2),
    ], axis=-1)
    return widths, truth


def _quadratic(widths, weighted_residual, total, component):
    square = np.einsum("rt,rts,rts->rs", widths, total, component)
    cross = 2 * np.einsum("rts,rts->rs", weighted_residual, component)
    return _with_joint(square), _with_joint(cross)


def _binned_delta(delta, routes, mask):
    row, tree = np.nonzero(mask)
    n_rows, n_trees = routes.shape
    weights = csr_matrix(
        (np.full(len(row), 1.0 / n_trees), (row, routes[row, tree])),
        shape=(n_rows, len(delta)),
    )
    return (weights @ delta.reshape(len(delta), -1)).reshape(n_rows, *delta.shape[1:])


def _discrimination(support, gain):
    """Descriptive rank statistics, with ties and empty sign groups explicit."""
    n = len(gain)
    positive = gain > 0
    n_positive = int(positive.sum())
    n_negative = int((gain < 0).sum())
    spearman = auc = np.nan
    if n >= 2:
        x, y = rankdata(support), rankdata(gain)
        x -= x.mean()
        y -= y.mean()
        if np.any(x) and np.any(y):
            spearman = float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y)))
        if 0 < n_positive < n:
            ranks = x + (n + 1) / 2
            auc = float((ranks[positive].sum() - n_positive * (n_positive + 1) / 2)
                        / (n_positive * (n - n_positive)))
    return spearman, auc, n_positive, n_negative, n - n_positive - n_negative


def _active_local_pairs(routes, local, active, company_index, n_leaves):
    """Average active weeks at each unique (company, leaf) before ranking leaf gains."""
    key = company_index[:, None] * n_leaves + routes
    active_keys, inverse, counts = np.unique(key[active], return_inverse=True, return_counts=True)
    gain = np.bincount(inverse, weights=local[..., -1][active], minlength=len(active_keys)) / counts
    return active_keys // n_leaves, active_keys % n_leaves, gain


def _path_exposure(routes, mask, company_index, company_weeks):
    weekly = mask.sum(axis=1)
    total = np.bincount(company_index, weights=weekly, minlength=len(company_weeks))
    return {
        "companies": int(np.count_nonzero(total)),
        "weeks": int(np.count_nonzero(weekly)),
        "paths": int(weekly.sum()),
        "unique_leaves": int(np.unique(routes[mask]).size),
        "company_equal_path_share": _mean(total / (company_weeks * routes.shape[1])),
    }


def _weighted_exposure_mean(values, route, mask, ci, weeks):
    routed = values[route]
    valid = mask & np.isfinite(routed)
    weekly_sum = np.where(valid, routed, 0.0).sum(axis=1) / route.shape[1]
    weekly_share = valid.sum(axis=1) / route.shape[1]
    means = _company_mean(np.column_stack([weekly_sum, weekly_share]), ci, len(weeks))
    share = means[:, 1].sum()
    return float(means[:, 0].sum() / share) if share > 0 else np.nan


def _panel_exposure(meta, route, path_bins, dimensions, covariates, ci, weeks):
    rows = []
    masks = [np.ones(route.shape, dtype=bool)] + [path_bins == b for b in range(len(BINS))]
    for label, mask in zip(("all", *BINS), masks, strict=True):
        info = {**meta, "path_support_bin": label}
        rows.append({
            **info, "dimension": "all_paths", "category": "all",
            **_path_exposure(route, mask, ci, weeks),
            **{
                f"mean_{name}" if not name.startswith("mean_") else name: _weighted_exposure_mean(
                    value, route, mask, ci, weeks
                )
                for name, value in covariates.items()
            },
        })
        for dim, (values, categories) in dimensions.items():
            on_route = values[route]
            for category in categories:
                subset = mask & (on_route == category)
                rows.append({
                    **info, "dimension": dim, "category": str(category),
                    **_path_exposure(route, subset, ci, weeks),
                })
    return rows


def _direction_contributions(meta, route, path_bins, active, ci, company_codes, weeks, scoring):
    aggregate, details = [], []
    tested = scoring is not None and len(route) > 0
    nc = len(weeks)
    sum_difference = np.zeros((len(route), len(STATES)))
    sum_square = np.zeros_like(sum_difference)
    sum_local = np.zeros_like(sum_difference)
    if tested:
        delta, total, weights, residual, local = (
            scoring[name] for name in ("delta", "forest_delta", "widths", "weighted_residual", "local")
        )
    for b, label in enumerate(BINS):
        mask = path_bins == b
        exposure = _path_exposure(route, mask, ci, weeks)
        active_meta = _path_exposure(route, active & mask, ci, weeks)
        meta_bin = {
            **meta, "path_support_bin": label, **exposure,
            "active_companies": active_meta["companies"],
            "active_weeks": active_meta["weeks"],
            "active_paths": active_meta["paths"],
            "active_company_equal_path_share": active_meta["company_equal_path_share"],
        }
        square = cross = local_all = local_conditional = local_active_only = np.full(
            (nc, len(STATES)), np.nan
        )
        if tested:
            if mask.any():
                d_bin = _binned_delta(delta, route, mask)
                weekly_square, weekly_cross = _quadratic(weights, residual, total, d_bin)
            else:
                weekly_square = weekly_cross = np.zeros_like(sum_difference)
            sum_square += weekly_square
            sum_difference += weekly_square + weekly_cross
            square = _company_mean(weekly_square, ci, nc)
            cross = _company_mean(weekly_cross, ci, nc)

            applicable = mask.sum(axis=1)
            local_sum = np.einsum("rt,rts->rs", mask, local)
            local_contribution = local_sum / route.shape[1]
            sum_local += local_contribution
            local_all = _company_mean(local_contribution, ci, nc)
            has_path = applicable > 0
            local_conditional = _company_mean(
                local_sum[has_path] / applicable[has_path, None], ci[has_path], nc
            )
            active_mask = mask & scoring["local_active"]
            active_n = active_mask.sum(axis=1)
            has_active = active_n > 0
            active_sum = np.einsum("rt,rts->rs", active_mask, local)
            local_active_only = _company_mean(
                active_sum[has_active] / active_n[has_active, None], ci[has_active], nc
            )
            frame = _company_frame(company_codes, weeks, {
                "square_share": square, "cross_share": cross, "local_gain_contribution": local_all,
                "local_gain_if_exposed": local_conditional, "local_gain_if_active": local_active_only,
            })
            frame["paths"] = np.bincount(ci, weights=applicable, minlength=nc).astype(int)
            frame["local_active_paths"] = np.bincount(ci, weights=active_n, minlength=nc).astype(int)
            details.append(frame.assign(**meta, path_support_bin=label))

        for k, state in enumerate(STATES):
            aggregate.append({
                **meta_bin, "state": state, "square_share": _mean(square[:, k]),
                "cross_share": _mean(cross[:, k]), "score_difference": _mean(square[:, k] + cross[:, k]),
                "local_gain_contribution": _mean(local_all[:, k]),
                "local_gain_if_exposed": _mean(local_conditional[np.isfinite(local_conditional[:, k]), k]),
                "local_gain_if_active": _mean(local_active_only[np.isfinite(local_active_only[:, k]), k]),
                "local_active_companies": (
                    int(np.isfinite(local_active_only[:, k]).sum()) if tested else np.nan
                ),
                "local_active_weeks": int(has_active.sum()) if tested else np.nan,
                "local_active_paths": int(active_n.sum()) if tested else np.nan,
            })
    verification = {"forest_score": 0.0, "symmetric_square": 0.0, "local_additivity": 0.0}
    if tested:
        sq, _ = _quadratic(weights, residual, total, total)
        verification = {
            "forest_score": outer._max_error(sum_difference, scoring["score_difference"]),
            "symmetric_square": outer._max_error(sum_square, sq),
            "local_additivity": outer._max_error(sum_local, local.mean(axis=1)),
        }
        outer._require(max(verification.values()) < TOL, f"Path contribution identity failed: {meta}.")
    return aggregate, details, verification


def _rank_summary(meta, company, gate, local_pairs):
    results = []
    if meta["months"] < 0 or not len(company):
        return results
    fields = ("spearman", "auc_positive_gain", "positive", "negative", "ties_at_zero")
    for gain_name in ("gain_vs_B", "gain_U_matched_h", "gain_U_fixed025", "gain_leaf_local_025"):
        gain = company[f"{gain_name}_joint"].to_numpy()
        measures = _discrimination(company.gate.to_numpy(), gain)
        results.append({
            **meta, "level": "company", "gain_metric": gain_name, "observations": len(gain),
            "companies": len(company), "valid_spearman_companies": np.nan, "valid_auc_companies": np.nan,
            **dict(zip(fields, measures, strict=True)),
        })
    pair_company, pair_leaf, pair_gain = local_pairs
    per_company = np.empty((len(company), len(fields)))
    starts = np.searchsorted(pair_company, np.arange(len(company) + 1))
    for i, (start, end) in enumerate(zip(starts[:-1], starts[1:], strict=True)):
        per_company[i] = _discrimination(gate[pair_leaf[start:end]], pair_gain[start:end])
    valid = np.isfinite(per_company[:, :2])
    results.append({
        **meta, "level": "within_company_leaf", "gain_metric": "gain_leaf_local_025_active",
        "observations": len(pair_gain), "companies": int(np.unique(pair_company).size),
        "valid_spearman_companies": int(valid[:, 0].sum()),
        "valid_auc_companies": int(valid[:, 1].sum()),
        "spearman": _mean(per_company[valid[:, 0], 0]),
        "auc_positive_gain": _mean(per_company[valid[:, 1], 1]),
        **{field: int(per_company[:, i].sum()) for i, field in enumerate(fields[2:], start=2)},
    })
    return results


def _company_diagnostics(meta, code, ci, weeks, path_gate, active, gains):
    company = _company_frame(
        code, weeks, {
            name: _company_mean(values, ci, len(code)) for name, values in gains.items()
        },
    )
    exposure = np.column_stack([
        path_gate.mean(axis=1), (path_gate > 0).mean(axis=1), active.mean(axis=1)
    ])
    columns = ["gate", "positive_gate_path_fraction", "updated_path_fraction"]
    company[columns] = _company_mean(exposure, ci, len(code))
    company["company_support_bin"] = np.asarray(BINS)[_bin(company.gate.to_numpy())]
    return company.assign(**meta)


def _check_curve_data(model, development):
    methods = {name: i for i, name in enumerate(model["methods"].tolist())}
    outer._require(
        len(methods) == len(model["methods"]) and {outer.BASE, *CORE} <= methods.keys(),
        "Primary support diagnostics require the locked baseline and all five core methods.",
    )
    base, target, edges = [development[name] for name in ("B", "T", "edges")]
    outer._require(
        np.array_equal(model["curves"][methods[outer.BASE]], base)
        and np.array_equal(model["edges"], edges)
        and np.array_equal(base[..., 1], target[..., 1]),
        "Locked diagnostic baseline, grid or protected delisting disagrees with the development cache.",
    )
    direction = target - base
    for method in CORE:
        i = methods[method]
        h, gate, curve = float(model["h"][i]), model["leaf_gate"][i], model["curves"][i]
        outer._require(
            bool(model["same_action"][i])
            and ("direction" not in model or model["direction"][i] == "linear")
            and 0 <= h <= 1 and curve.shape == base.shape and gate.shape == (len(base),)
            and outer._max_error(curve, base + h * gate[:, None, None] * direction) < TOL,
            f"{method} does not implement the locked primary action.",
        )
        _bin(gate)
    fixed_index = methods[GLOBAL]
    outer._require(
        model["h"][fixed_index] == FIXED_H and (model["leaf_gate"][fixed_index] == 1.0).all(),
        "B_Global_h025 must be the common fixed action in all leaves.",
    )
    return methods, base, target, edges


def _first_action_day(delta, edges):
    changed = np.any(delta != 0, axis=-1)
    return np.where(changed.any(axis=-1), edges[np.argmax(changed, axis=-1)], np.inf)


def _window_base(base_prediction, target_prediction, edges, index, days, time, event, base_score, fixed_score):
    time, event = time[index], event[index]
    base = base_prediction[index]
    widths, truth = _interval_weights(edges, days, time, event)
    weighted_residual = widths[..., None] * base - truth
    target_delta = target_prediction[index] - base
    global_square, global_cross = _quadratic(widths, weighted_residual, target_delta, target_delta)
    global_error = outer._max_error(
        FIXED_H ** 2 * global_square + FIXED_H * global_cross, fixed_score - base_score,
    )
    sample = np.unique(np.linspace(0, len(days) - 1, min(31, len(days)), dtype=int))
    base_error = outer._max_error(
        outer.score_curves(base[sample], edges, days[sample], time[sample], event[sample])[0],
        base_score[sample],
    )
    outer._require(max(global_error, base_error) < TOL, "Fixed action or baseline score did not reproduce.")
    return widths, weighted_residual, global_square, global_cross, global_error, base_error


def _diagnose(v1, cache, out, stage, year):
    private = out / "private"
    model = outer.load(private / "model.npz")
    development = outer.load(cache / "private/development.npz")
    methods, base, target, edges = _check_curve_data(model, development)
    panel_counts, panel_gains, gate_data = _panel_metadata(private, cache, len(base))

    rows = pd.read_parquet(
        v1 / f"baseline/data/{year}_test_rows.parquet",
        columns=["row_id", "code", "landmark", "annual_time", "annual_event", "administrative_cutoff"],
    )
    routes = outer.load(private / "test_routes.npz")
    route = routes["routes"]
    outer._require(
        rows.row_id.is_unique and rows.code.notna().all()
        and np.array_equal(routes["row_ids"], rows.row_id.to_numpy(str))
        and route.shape == (len(rows), 96)
        and np.issubdtype(route.dtype, np.integer)
        and ((0 <= route) & (route < len(base))).all(),
        "Outer routes are not aligned to the unchanged evaluation rows and frozen tree order.",
    )
    outer._require(
        not np.isin(rows.code.to_numpy(str), development["codes"]).any(),
        "The outer support diagnostic includes a development company.",
    )
    windows = outer._windows(rows, edges)
    scores = {
        method: _read_scores(private, year, method, rows, windows)
        for method in (outer.BASE, *CORE)
    }
    evaluation_weeks = len(rows)
    windows = {-1: (np.arange(evaluation_weeks), None, evaluation_weeks), **windows}
    time = rows.annual_time.to_numpy(float)
    event = rows.annual_event.to_numpy(int)
    codes = rows.code.to_numpy(str)
    all_directions = {method: model["curves"][methods[method]] - base for method in CORE}
    first_method_action = {method: _first_action_day(x, edges) for method, x in all_directions.items()}
    fixed = model["curves"][methods[GLOBAL]]
    base_prediction = outer.forest_predict(base, route)
    target_prediction = outer.forest_predict(target, route)
    prediction = {
        method: outer.forest_predict(model["curves"][methods[method]], route) for method in CORE
    }
    by_method = {}
    for method in CORE:
        i = methods[method]
        gate = model["leaf_gate"][i]
        by_method[method] = (
            float(model["h"][i]), gate, _method_panels(method, gate, panel_counts, panel_gains, gate_data)
        )

    company_results, path_results, exposure_results, ranks = [], [], [], []
    company_detail, path_detail = [], []
    largest = dict.fromkeys(
        ("base_scores", "fixed_global", "matched_global", "direct_local",
         "forest_score", "symmetric_square", "local_additivity"),
        0.0,
    )
    ordinary_windows = {}
    for months, (index, days, calendar_weeks) in windows.items():
        path = route[index]
        company_codes, ci, weeks = np.unique(codes[index], return_inverse=True, return_counts=True)
        meta = {
            "year": year, "months": months, "direction": "linear",
            "overall_companies": len(weeks), "overall_weeks": len(index), "overall_paths": path.size,
            "calendar_mature_weeks": calendar_weeks, "trees": route.shape[1],
        }
        local_pairs = None
        scored = months >= 0 and len(index) > 0
        if scored:
            base_score, fixed_score = scores[outer.BASE][months], scores[GLOBAL][months]
            widths, weighted_residual, global_square, global_cross, fixed_error, base_error = _window_base(
                base_prediction, target_prediction, edges, index, days, time, event, base_score, fixed_score
            )
            local, direct_error = _local_gain(base, fixed, edges, path, days, time[index], event[index])
            local_active = days[:, None] > first_method_action[GLOBAL][path]
            outer._require(
                outer._max_error(local[~local_active], 0.0) < TOL,
                "The local gain changed action-free paths.",
            )
            local_pairs = _active_local_pairs(path, local, local_active, ci, len(base))
            for name, error in (("base_scores", base_error), ("fixed_global", fixed_error),
                                ("direct_local", direct_error)):
                largest[name] = max(largest[name], error)
            global_by_step = {}
            sample = np.unique(np.linspace(0, len(index) - 1, min(29, len(index)), dtype=int))
            for selected_h in sorted({details[0] for details in by_method.values()}):
                matched = -(selected_h ** 2 * global_square + selected_h * global_cross)
                probe = base_prediction[index[sample]] + selected_h * (
                    target_prediction[index[sample]] - base_prediction[index[sample]]
                )
                probe_score = outer.score_curves(
                    probe, edges, days[sample], time[index[sample]], event[index[sample]]
                )[0]
                error = outer._max_error(matched[sample], base_score[sample] - probe_score)
                outer._require(error < TOL, "The global action at the matched step failed direct scoring.")
                largest["matched_global"] = max(largest["matched_global"], error)
                global_by_step[selected_h] = matched
        if months >= 0:
            ordinary_windows[str(months)] = {
                "companies": len(company_codes), "weeks": len(index),
                "calendar_mature_weeks": calendar_weeks,
            }
        for method, (h, gate, (dimensions, covariates)) in by_method.items():
            pair = PAIRED.get(method, "")
            info = {**meta, "method": method, "paired_method": pair, "selected_h": h, "local_h": FIXED_H}
            path_gate = gate[path]
            path_bins = _bin(path_gate)
            first = first_method_action[method][path]
            active = np.isfinite(first) if months < 0 else days[:, None] > first
            gains = {
                key: np.full((len(index), len(STATES)), np.nan)
                for key in ("gain_vs_B", "gain_U_matched_h", "gain_U_fixed025", "gain_leaf_local_025")
            }
            if pair:
                gains["paired_gain"] = np.full((len(index), len(STATES)), np.nan)
            scoring = None
            if scored:
                method_score = scores[method][months]
                gains.update(
                    gain_vs_B=base_score - method_score, gain_U_matched_h=global_by_step[h],
                    gain_U_fixed025=base_score - fixed_score,
                    gain_leaf_local_025=local.mean(axis=1),
                )
                if pair:
                    gains["paired_gain"] = scores[pair][months] - method_score
                scoring = {
                    "delta": all_directions[method], "forest_delta": prediction[method][index] - base_prediction[index],
                    "widths": widths, "weighted_residual": weighted_residual, "local": local,
                    "local_active": local_active, "score_difference": method_score - base_score,
                }

            company = _company_diagnostics(info, company_codes, ci, weeks, path_gate, active, gains)
            rng = np.random.default_rng(np.random.SeedSequence(
                [BOOTSTRAP_SEED, year, months + 1, CORE.index(method), 25]
            ))
            company_results.extend(_company_gain(info, company, rng))
            company_detail.append(company)
            exposure_results.extend(_panel_exposure(info, path, path_bins, dimensions, covariates, ci, weeks))
            pieces, detail, verification = _direction_contributions(
                info, path, path_bins, active, ci, company_codes, weeks, scoring
            )
            path_results.extend(pieces)
            path_detail.extend(detail)
            ranks.extend(_rank_summary(info, company, gate, local_pairs))
            for name, error in verification.items():
                largest[name] = max(largest[name], error)

    path_frame = pd.DataFrame(path_results)
    score_cols = ["square_share", "cross_share", "score_difference"]
    local_cols = [name for name in path_frame if name.startswith("local_") and name != "local_h"]
    pd.DataFrame(company_results).to_csv(stage / "results/support_company_gain.csv", index=False)
    path_frame.drop(columns=local_cols).to_csv(stage / "results/support_path_contribution.csv", index=False)
    path_frame.drop(columns=score_cols).to_csv(stage / "results/support_leaf_local_gain.csv", index=False)
    pd.DataFrame(ranks).to_csv(stage / "results/support_gain_discrimination.csv", index=False)
    pd.DataFrame(exposure_results).to_csv(stage / "results/support_panel_exposure.csv", index=False)
    pd.concat(company_detail, ignore_index=True).to_parquet(
        stage / "private/support_company_detail.parquet", index=False,
    )
    if path_detail:
        pd.concat(path_detail, ignore_index=True).to_parquet(
            stage / "private/support_path_company_detail.parquet", index=False,
        )

    return {
        "status": "passed", "year": year, "evaluation_weeks": evaluation_weeks,
        "evaluation_companies": int(np.unique(codes).size), "audited_windows": ordinary_windows,
        "methods": CORE, "direction": "linear", "fixed_diagnostic_h": FIXED_H,
        "exact_zero_target_direction": bool(np.array_equal(target, base)),
        "bootstrap_reps": BOOTSTRAP_REPS, "bootstrap_seed": BOOTSTRAP_SEED, "support_bins": BINS,
        "absolute_tolerance": TOL, "max_absolute_errors": largest,
        "no_refit_or_selection": True, "paths_are_not_sampling_units": True,
    }


def run_year(v1_root, cache_dir, year_out, year):
    """Validate all locked models before opening any outer label or score."""
    v1, cache, out = map(Path, (v1_root, cache_dir, year_out))
    year = int(year)
    lock, lock_hash = outer._verify_lock(out, year)
    outer._require(tuple(PROTOCOL["support_bins"]) == BIN_ENDS and TOL == outer.SCORE_TOLERANCE,
                   "The locked support bins or score tolerance differ from protocol.")
    if cache.name != f"year_{year}" and not (cache / "private/development.npz").is_file():
        cache /= f"year_{year}"
    receipt_file = out / "audit/full_entrypoint.json"
    receipt = json.loads(receipt_file.read_text())
    outer._require(
        receipt.get("status") == "passed"
        and receipt.get("year") == year
        and receipt.get("selection_lock_sha256") == lock_hash
        and receipt.get("model_sha256") == lock["years"][str(year)]["model_sha256"],
        "The outer-evaluation entrypoint must match the all-year lock and have succeeded.",
    )
    inputs = {
        "outer_rows": v1 / f"baseline/data/{year}_test_rows.parquet",
        "routes": out / "private/test_routes.npz",
        "gate_diagnostics": out / "private/gate_diagnostics.parquet",
        "development": cache / "private/development.npz",
        "development_panel_gains": cache / "private/leaf_panel_gains.parquet",
        "outer_receipt": receipt_file,
        "protocol": PROTOCOL_PATH,
        **{
            f"scores_{method}": out / f"private/scores_{year}_{method}.parquet"
            for method in (outer.BASE, *CORE)
        },
    }
    hashes = {name: outer.digest(path) for name, path in inputs.items()}
    with TemporaryDirectory(prefix=".support-diagnostics-", dir=out) as tmp:
        stage = Path(tmp)
        for part in ("private", "results", "audit"):
            (stage / part).mkdir(mode=0o700)
        audit = _diagnose(v1, cache, out, stage, year)
        _, end_lock_hash = outer._verify_lock(out, year)
        outer._require(
            end_lock_hash == lock_hash
            and all(outer.digest(path) == hashes[name] for name, path in inputs.items()),
            "An input or selection lock changed during support diagnostics.",
        )
        audit.update(
            selection_lock_sha256=lock_hash,
            model_sha256=lock["years"][str(year)]["model_sha256"],
            inputs_sha256=hashes, inputs_unchanged=True,
        )
        outer.js(stage / "audit/support_diagnostics.json", audit)
        for part in ("private", "results", "audit"):
            for item in sorted((stage / part).iterdir()):
                item.replace(out / part / item.name)
    print("SUPPORT DIAGNOSTICS PASSED", year, audit["max_absolute_errors"], flush=True)
    return audit


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--v1-root", type=Path, required=True)
    cli.add_argument("--cache-dir", type=Path, required=True)
    cli.add_argument("--year-out", type=Path, required=True)
    cli.add_argument("--year", type=int, required=True)
    args = cli.parse_args()
    run_year(args.v1_root, args.cache_dir, args.year_out, args.year)
