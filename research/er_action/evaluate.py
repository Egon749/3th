"""Evaluate locked action models on the frozen outer cohorts."""

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
import pandas as pd


RESEARCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RESEARCH / "er_curve"))
sys.path.append(str(RESEARCH / "er_safe"))

from audit import direct_forest, direct_loss, local_artifact
from common import CFG, STATES, CIFExpansion, csv, digest, forest_predict, js, load
from decompose_loss import terms
from mixture import score_curves
from run import fload, route_forests


YEARS = tuple(CFG["years"])
MONTHS = (0, 6, 12, 18, 24)
BASE = "B_Base"
HISTORICAL = {
    "F_HistoricalER": "Protected_ER_increment",
    "F_HistoricalLinear": "Protected_linear_increment",
}
METRICS = ("IBS", "Brier", "prediction", "observed")
PROBABILITY_TOLERANCE = 1e-12
SCORE_TOLERANCE = 1e-10
DECIMAL_ROW_ID = re.compile(r"0|[1-9][0-9]*")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _canonical_row_ids(ids, source):
    """Validate unique nonnegative decimal identifiers and preserve row order."""
    values = np.asarray(ids, dtype=object)
    _require(values.ndim == 1, f"{source} row IDs must be one-dimensional.")
    canonical = []
    for value in values:
        _require(
            isinstance(value, (str, int, np.integer))
            and not isinstance(value, (bool, np.bool_))
            and DECIMAL_ROW_ID.fullmatch(str(value)) is not None,
            f"{source} contains a row ID outside the canonical decimal format.",
        )
        canonical.append(str(value))
    result = np.asarray(canonical, dtype=str)
    _require(np.unique(result).size == result.size, f"{source} contains duplicate row IDs.")
    return result


def _match_row_ids(ids, expected, source):
    canonical = _canonical_row_ids(ids, source)
    _require(np.array_equal(canonical, expected), f"{source} row IDs or their order differ from V1.")
    return {
        "row_id_dtype": str(np.asarray(ids).dtype),
        "rows": canonical.size,
        "unique": True,
        "order_matches_v1_parquet": True,
        "row_id_mismatches": 0,
    }


def _route_regression(archived, routes, row_ids, source):
    checks = _match_row_ids(archived["row_ids"], row_ids, source)
    _require(np.array_equal(archived["routes"], routes), f"{source} route matrix differs from the reroute.")
    return {
        **checks,
        "route_dtype": str(archived["routes"].dtype),
        "paths": routes.size,
        "route_matrix_exact": True,
        "route_entry_mismatches": 0,
        "route_row_mismatches": 0,
    }


def _verify_lock(out, year):
    """Authenticate every year's saved model before opening outer files."""
    _require(year in YEARS and out.name == f"year_{year}", "Expected an annual output directory.")
    lock_path = out.parent / "audit/selection_locked.json"
    lock = json.loads(lock_path.read_text())
    _require(lock.get("status") == "locked", "The all-year lock must be finalized.")
    _require(set(lock["years"]) == set(map(str, YEARS)), "The lock must cover all deployment years.")
    locked_at = datetime.fromisoformat(lock["locked_at_utc"])
    _require(
        locked_at.tzinfo is not None and locked_at <= datetime.now(timezone.utc),
        "The lock must have a valid, timezone-aware timestamp.",
    )
    for y in YEARS:
        annual = out.parent / f"year_{y}"
        annual_lock = json.loads((annual / "audit/selection_locked.json").read_text())
        annual_at = datetime.fromisoformat(annual_lock["locked_at_utc"])
        _require(
            annual_lock.get("status") == "locked"
            and annual_at.tzinfo is not None
            and annual_at <= locked_at,
            f"Year {y} must be locked before the all-year lock.",
        )
        _require(
            digest(annual / "private/model.npz") == lock["years"][str(y)]["model_sha256"],
            f"The model for {y} differs from the locked model.",
        )
    return lock, digest(lock_path)


def _max_error(left, right):
    return float(np.max(np.abs(left - right), initial=0.0))


def _probability_checks(curves):
    _require(np.isfinite(curves).all(), "Curves contain nonfinite probabilities.")
    increments = np.diff(curves, axis=-2)
    checks = {
        "min_probability": float(curves.min()),
        "max_probability": float(curves.max()),
        "probability_error": _max_error(curves.sum(axis=-1), 1.0),
        "min_cif_increment": float(np.min(increments[..., 1:], initial=0.0)),
        "max_survival_increment": float(np.max(increments[..., 0], initial=0.0)),
    }
    _require(
        checks["min_probability"] >= -PROBABILITY_TOLERANCE
        and checks["max_probability"] <= 1 + PROBABILITY_TOLERANCE
        and checks["probability_error"] < PROBABILITY_TOLERANCE
        and checks["min_cif_increment"] >= -PROBABILITY_TOLERANCE
        and checks["max_survival_increment"] <= PROBABILITY_TOLERANCE,
        f"Invalid probability curve: {checks}",
    )
    return checks


def _windows(rows, edges):
    landmark = pd.to_datetime(rows.landmark)
    observed_at = landmark + pd.Timedelta(hours=15)
    administrative_end = pd.to_datetime(rows.administrative_cutoff) + pd.Timedelta(
        hours=23, minutes=59, seconds=59
    )
    capacity = (administrative_end - observed_at).dt.total_seconds().to_numpy() / 86400
    time = rows.annual_time.to_numpy(float)
    event = rows.annual_event.to_numpy(int)
    _require(
        np.isfinite(time).all() and (time >= 0).all() and np.isin(event, (0, 1, 2)).all(),
        "Unexpected outer evaluation times or event codes.",
    )
    windows = {}
    for months in MONTHS:
        if months == 0:
            days = np.minimum(capacity, edges[-1])
            calendar = capacity > 0
        else:
            days = ((landmark + pd.DateOffset(months=months)) - landmark).dt.days.to_numpy(float)
            calendar = (observed_at + pd.to_timedelta(days, unit="D") <= administrative_end).to_numpy()
        mask = calendar & (days <= edges[-1])
        _require(
            not np.any(mask & (event == 0) & (time < days - 1e-8)),
            f"Censoring precedes a mature horizon at {months} months.",
        )
        windows[months] = (np.flatnonzero(mask), days[mask], int(calendar.sum()))
    return windows


def _q2_basis(forests, reference, base, edges, development, previous_expansion):
    """Attach an explicit time-zero state to the original product-reference expansion."""
    trees, locations = [], []
    max_path = max(f.audit()["max_path_variables"] for f in forests)
    _require(max_path <= 2, "A frozen tree exceeds the two-variable path constraint.")
    for seed, member in zip(CFG["seeds"], forests):
        for tree_index, tree in enumerate(member.trees_):
            nodes = deepcopy(tree)
            for node_index, node in enumerate(nodes):
                if "cif" in node:
                    leaf = len(locations)
                    locations.append((int(seed), tree_index, node_index))
                    node["cif"] = np.vstack(([1.0, 0.0, 0.0], base[leaf]))
            trees.append(nodes)
    saved_locations = np.column_stack(
        [development[key] for key in ("leaf_seed", "leaf_tree", "leaf_node")]
    )
    _require(
        len(trees) == 96 and np.array_equal(locations, saved_locations),
        "The frozen tree count or leaf indexing differs from the development cache.",
    )
    template_forest = SimpleNamespace(
        trees_=trees,
        grid_=np.r_[0.0, edges],
        n_features_=reference.shape[1],
        audit=lambda: {"max_path_variables": max_path},
    )
    template = CIFExpansion.from_forest(template_forest, reference)
    old = CIFExpansion.load(previous_expansion)
    _require(
        old.reference_n == template.reference_n
        and old.n_features == template.n_features
        and np.array_equal(old.grid, edges)
        and all(
            np.array_equal(getattr(old, key), getattr(template, key))
            for key in ("features", "low", "high", "missing", "mass")
        )
        and np.array_equal(old.coefficients, template.coefficients[:, 1:])
        and _max_error(old.mu, template.mu[1:]) < PROBABILITY_TOLERANCE,
        "The baseline expansion differs from the archived leaf regions or product reference.",
    )
    return template


def _q2_check(template, curves, probe, probe_routes, expansion_file):
    template.coefficients[:, 1:] = curves / probe_routes.shape[1]
    template.mu = np.einsum("i,itk->tk", template.mass.prod(axis=1), template.coefficients)
    model = template.predict(probe)
    components = np.broadcast_to(template.mu, model.shape).copy()
    for feature in template.mains:
        components += template.component(probe, (feature,))
    for pair in template.pairs:
        components += template.component(probe, pair)
    errors = {
        "q_max": int((template.features >= 0).sum(axis=1).max()),
        "reconstruction_error": _max_error(model[:, 1:], direct_forest(curves, probe_routes)),
        "component_error": _max_error(model, components),
        "time_zero_error": _max_error(model[:, 0], np.array([1.0, 0.0, 0.0])),
    }
    _require(
        max(errors["reconstruction_error"], errors["component_error"], errors["time_zero_error"])
        < SCORE_TOLERANCE,
        f"Exact expansion failed reconstruction: {errors}",
    )
    template.save(expansion_file)
    return errors


def _prediction_regression(archived_path, predictions, row_ids, edges):
    archived = load(archived_path)
    checks = _match_row_ids(archived["row_ids"], row_ids, archived_path.name)
    _require(
        np.array_equal(archived["edges"], edges)
        and np.array_equal(archived["states"], predictions),
        f"Prediction regression against {archived_path.name} failed.",
    )
    return checks


def _score_rows(rows, indices, days, vals, year, months, method):
    scores = rows.iloc[indices][["row_id", "code", "landmark"]].copy()
    scores = scores.assign(year=year, months=months, method=method, h_days=days)
    for metric, values in zip(METRICS, vals):
        for k, state in enumerate(STATES):
            scores[f"{metric}_{state}"] = values[:, k]
    return scores


def _score_regression(scores, archived):
    _require(
        len(scores) == len(archived)
        and np.array_equal(scores["row_id"], archived["row_id"])
        and np.array_equal(scores["code"], archived["code"])
        and np.array_equal(scores["h_days"], archived["h_days"]),
        "The baseline score rows, companies, or scoring horizons changed.",
    )
    columns = [f"{metric}_{state}" for metric in METRICS for state in STATES]
    error = _max_error(scores[columns].to_numpy(), archived[columns].to_numpy())
    _require(error < PROBABILITY_TOLERANCE, f"Archived baseline score error is {error:g}.")
    return error


def _direction_labels(square, cross):
    """Classify a fixed positive direction at step 1 using only its loss terms."""
    delta = square + 2 * cross
    active = square > 0
    optimum = np.divide(-cross, square, out=np.full_like(square, np.nan), where=active)
    classification = np.select(
        (
            ~active,
            cross >= 0,
            delta > 0,
            delta < 0,
        ),
        ("zero_update", "wrong_direction", "correct_too_large", "correct_improving"),
        default="correct_neutral",
    )
    return {
        "classification": classification,
        "quadratic_optimum_unconstrained": optimum,
        "quadratic_optimum_in_0_1": np.clip(optimum, 0.0, 1.0),
        "too_weak_at_step_1": active & (optimum > 1.0),
    }


def _loss_decomposition(base, prediction, unit, edges, days, time, event, score_delta, codes, h, meta):
    square, twice_cross = terms(base, prediction, edges, days, time, event)
    unit_square, unit_twice_cross = terms(base, unit, edges, days, time, event)
    # The unit direction holds the selected gate fixed and removes only the h multiplier.
    identity_error = _max_error(square + twice_cross, score_delta)
    normalization_error = max(
        _max_error(square, h * h * unit_square),
        _max_error(twice_cross, h * unit_twice_cross),
    )
    _require(
        max(identity_error, normalization_error) < SCORE_TOLERANCE,
        "Independent loss decomposition does not agree with the score or the locked step.",
    )
    company_frames, summaries = [], []
    for k, state in enumerate(STATES):
        info = dict(meta, state=state, reference=BASE, selected_h=h, lambda_actual=1.0)
        weeks = pd.DataFrame(
            {
                "code": codes,
                "A": square[:, k],
                "C": twice_cross[:, k] / 2,
                "score_difference": score_delta[:, k],
                "unit_A": unit_square[:, k],
                "unit_C": unit_twice_cross[:, k] / 2,
            }
        )
        grouped = weeks.groupby("code", sort=True)
        companies = grouped.mean()
        means = companies.mean().to_dict()
        summaries.append(
            {
                **info,
                **means,
                "difference": means["A"] + 2 * means["C"],
                "unit_difference_at_1": means["unit_A"] + 2 * means["unit_C"],
                "companies": len(companies),
                "weeks": len(weeks),
                **{
                    key: value.item()
                    for key, value in _direction_labels(
                        np.array(means["A"]), np.array(means["C"])
                    ).items()
                },
                **{
                    f"unit_{key}": value.item()
                    for key, value in _direction_labels(
                        np.array(means["unit_A"]), np.array(means["unit_C"])
                    ).items()
                },
            }
        )
        companies["weeks"] = grouped.size()
        companies["difference"] = companies.A + 2 * companies.C
        companies["unit_difference_at_1"] = companies.unit_A + 2 * companies.unit_C
        labels = _direction_labels(companies.A.to_numpy(), companies.C.to_numpy())
        unit_labels = _direction_labels(companies.unit_A.to_numpy(), companies.unit_C.to_numpy())
        company_frames.append(
            companies.reset_index().assign(
                **info,
                **labels,
                **{f"unit_{key}": value for key, value in unit_labels.items()},
            )
        )
    return pd.concat(company_frames, ignore_index=True), summaries, identity_error, normalization_error


def _gate_exposure(routes, codes, leaf_gate, active_leaves, h):
    gate = leaf_gate[routes]
    active_paths = active_leaves[routes]
    in_any_active_path = active_paths.any(axis=1)
    week = pd.DataFrame(
        {
            "code": codes,
            "gate": gate.mean(axis=1),
            "step": h * gate.mean(axis=1),
            "positive_gate_fraction": (gate > 0).mean(axis=1),
            "updated_path_fraction": active_paths.mean(axis=1),
        }
    )
    company = week.groupby("code", sort=True).mean()
    return {
        **{f"company_equal_{column}": float(company[column].mean()) for column in company},
        "companies": len(company),
        "companies_with_positive_gate": int(pd.Series(codes[(gate > 0).any(axis=1)]).nunique()),
        "companies_with_update": int(pd.Series(codes[in_any_active_path]).nunique()),
        "weeks": len(gate),
        "weeks_with_update": int(in_any_active_path.sum()),
        "positive_gate_paths": int((gate > 0).sum()),
        "updated_paths": int(active_paths.sum()),
        "total_paths": int(gate.size),
    }


def _evaluate(v1_root, curve_run, protected_run, cache, out, stage, year, lock, lock_digest):
    started = datetime.now(timezone.utc)
    model = load(out / "private/model.npz")
    development = load(cache / "private/development.npz")
    edges = model["edges"]
    methods = model["methods"].tolist()
    curves = model["curves"]
    same_action = model["same_action"]
    directions = model["direction"]
    h_values = model["h"]
    leaf_gates = model["leaf_gate"]
    base, pooled = development["B"], development["Pooled_AJ"]
    targets = {"linear": development["T"], "recent": development["T_recent"]}
    _require(
        isinstance(methods, list)
        and len(methods) == len(set(methods))
        and BASE in methods
        and all(isinstance(m, str) and re.fullmatch(r"[A-Za-z0-9_]+", m) for m in methods),
        "The model must contain distinct path-safe method labels and the frozen baseline.",
    )
    _require(
        edges.ndim == 1
        and len(edges) > 0
        and np.array_equal(edges, development["edges"])
        and np.isfinite(edges).all()
        and edges[0] > 0
        and (np.diff(edges) > 0).all()
        and curves.ndim == 4
        and curves.shape == (len(methods), len(base), len(edges), 3)
        and curves[0].shape == base.shape == pooled.shape
        and all(target.shape == base.shape for target in targets.values())
        and leaf_gates.shape == curves.shape[:2]
        and h_values.shape == same_action.shape == directions.shape == (len(methods),)
        and same_action.dtype == np.bool_,
        "The model and development cache have incompatible curve, grid, or gate dimensions.",
    )
    _require(
        np.isin(directions, (*targets, "historical")).all()
        and np.array_equal(directions == "historical", ~same_action),
        "The action flags disagree with the registered direction labels.",
    )
    base_index = methods.index(BASE)
    _require(
        bool(same_action[base_index]) and np.array_equal(curves[base_index], base),
        "B_Base differs from the frozen baseline or its action flag is missing.",
    )
    for target in targets.values():
        _probability_checks(target)
    _require(
        np.array_equal(curves[..., 1], np.broadcast_to(pooled[..., 1], curves[..., 1].shape))
        and all(np.array_equal(target[..., 1], pooled[..., 1]) for target in targets.values()),
        "A protected leaf changes the delisting CIF.",
    )

    old_private = protected_run / f"year_{year}/private"
    curve_private = curve_run / f"year_{year}/private"
    forests = fload(curve_run / f"contexts/{year}_full")
    training = pd.read_parquet(v1_root / f"baseline/data/{year}_train_rows.parquet", columns=["code"])
    rows = pd.read_parquet(
        v1_root / f"baseline/data/{year}_test_rows.parquet",
        columns=["row_id", "code", "landmark", "annual_time", "annual_event", "administrative_cutoff"],
    )
    raw_row_ids = rows.row_id.to_numpy()
    row_ids = _canonical_row_ids(raw_row_ids, "V1 test parquet")
    row_id_checks = {
        "representation": "canonical_nonnegative_decimal_unicode",
        "v1_test_parquet": {
            "row_id_dtype": str(raw_row_ids.dtype),
            "rows": len(row_ids),
            "unique": True,
        },
    }
    with np.load(v1_root / f"baseline/data/{year}_test.npz", allow_pickle=False) as test:
        row_id_checks["v1_test_npz"] = _match_row_ids(test["row_ids"], row_ids, "V1 test NPZ")
        X = test["X_B"]
    codes = rows.code.to_numpy(str)
    route = route_forests(forests, X)
    _require(
        rows.row_id.is_unique
        and rows.code.notna().all()
        and route.shape == (len(rows), 96)
        and route.min() >= 0
        and route.max() < len(base),
        "Outer rows or routed leaf indices are invalid.",
    )
    _require(
        set(codes).isdisjoint(training.code.astype(str))
        and not np.isin(codes, development["codes"]).any(),
        "An outer company also appears in predeployment data.",
    )
    row_id_checks["reroute_dtype"] = str(route.dtype)
    row_id_checks["route_archives"] = {
        "protected": _route_regression(
            load(old_private / "test_routes.npz"), route, row_ids, "Archived protected routes"
        ),
        "curve": _route_regression(
            local_artifact(curve_private / "test_routes.npz"), route, row_ids, "Archived curve routes"
        ),
    }
    np.savez_compressed(stage / "private/test_routes.npz", row_ids=row_ids, routes=route)

    time = rows.annual_time.to_numpy(float)
    event = rows.annual_event.to_numpy(int)
    windows = _windows(rows, edges)
    base_weekly = pd.read_parquet(old_private / f"scores_{year}_Protected_linear.parquet")
    base_prediction = forest_predict(base, route)
    pooled_prediction = forest_predict(pooled, route)
    row_id_checks["prediction_archives"] = {
        "Protected_linear": _prediction_regression(
            old_private / f"predictions_{year}_Protected_linear.npz", base_prediction, row_ids, edges
        ),
        "Pooled_AJ": _prediction_regression(
            old_private / f"predictions_{year}_Pooled_AJ.npz", pooled_prediction, row_ids, edges
        ),
    }

    reference = development["X_reference"]
    template = _q2_basis(
        forests, reference, base, edges, development, old_private / "expansion_Protected_linear.npz"
    )
    sample_ref = np.unique(np.linspace(0, len(reference) - 1, 64, dtype=int))
    sample_test = np.unique(np.linspace(0, len(X) - 1, 64, dtype=int))
    probe = np.vstack([reference[sample_ref], X[sample_test], np.full((1, reference.shape[1]), np.nan)])
    probe_routes = route_forests(forests, probe)
    base_losses, maturity = {}, []
    for months, (ix, days, calendar_weeks) in windows.items():
        maturity.append(
            {
                "year": year,
                "months": months,
                "companies": int(pd.Series(codes[ix]).nunique()),
                "weeks": len(ix),
                "calendar_mature_weeks": calendar_weeks,
                "unsupported_weeks": calendar_weeks - len(ix),
                "h_min": float(days.min()) if len(days) else None,
                "h_max": float(days.max()) if len(days) else None,
            }
        )
        if len(ix):
            base_losses[months] = score_curves(base_prediction[ix], edges, days, time[ix], event[ix])[0]
    if year == 2025:
        expected = {18: (52, 201), 24: (0, 0)}
        for record in maturity:
            if record["months"] in expected:
                _require(
                    (record["companies"], record["weeks"]) == expected[record["months"]],
                    f"Unexpected 2025 maturity: {record}",
                )

    scores, structural, decomposition, company_decomposition, exposure = [], [], [], [], []
    max_archived_score_error = max_direct_score_error = max_routing_error = 0.0
    max_identity_error = max_normalization_error = 0.0
    all_rows = np.arange(len(rows))
    direction_curves = {name: target - base for name, target in targets.items()}
    for mi, (method, curve) in enumerate(zip(methods, curves)):
        action = bool(same_action[mi])
        direction = str(directions[mi])
        prediction = forest_predict(curve, route)
        _require(
            np.array_equal(prediction[..., 1], pooled_prediction[..., 1]),
            f"{method} changes the outer delisting CIF.",
        )
        leaf_checks, forest_checks = _probability_checks(curve), _probability_checks(prediction)
        route_error = _max_error(prediction, direct_forest(curve, route))
        _require(route_error < PROBABILITY_TOLERANCE, f"{method} differs from 1/96 tree weighting.")
        max_routing_error = max(max_routing_error, route_error)
        meta = {"year": year, "method": method, "same_action": action, "direction": direction}
        structural.append(
            {
                **meta,
                **leaf_checks,
                **{f"forest_{key}": value for key, value in forest_checks.items()},
                **_q2_check(template, curve, probe, probe_routes, stage / f"private/expansion_{method}.npz"),
                "delisting_cif_leaf_bitwise": True,
                "delisting_cif_forest_bitwise": True,
                "equal_tree_average_error": route_error,
                "trees": route.shape[1],
                "support_days": float(edges[-1]),
            }
        )
        np.savez_compressed(
            stage / f"private/predictions_{year}_{method}.npz",
            edges=edges, states=prediction, row_ids=row_ids,
        )

        if action:
            h = float(h_values[mi])
            gate = leaf_gates[mi]
            _require(
                np.isfinite(h) and 0 <= h <= 1 and np.isfinite(gate).all()
                and (gate >= 0).all() and (gate <= 1).all(),
                f"{method} has an invalid leaf gate or selected step.",
            )
            leaf_update = gate[:, None, None] * direction_curves[direction]
            _require(
                _max_error(curve, base + h * leaf_update) < PROBABILITY_TOLERANCE,
                f"{method} does not implement its locked {direction} direction, leaf gate and step.",
            )
            leaves_with_update = np.any(curve != base, axis=(1, 2))
            _require(
                not np.any(leaves_with_update & ((h == 0) | ~np.any(leaf_update != 0, axis=(1, 2)))),
                f"{method} changed a zero-step or zero-action leaf.",
            )
            unit = forest_predict(base + leaf_update, route)
            exposure.append(
                dict(meta, months=-1, h=h, **_gate_exposure(route, codes, gate, leaves_with_update, h))
            )
        elif method in HISTORICAL:
            original = HISTORICAL[method]
            _require(np.array_equal(curve, development[original]), f"{method} changed its archived curve.")
            row_id_checks["prediction_archives"][original] = _prediction_regression(
                old_private / f"predictions_{year}_{original}.npz", prediction, row_ids, edges
            )

        weekly = []
        for months, (ix, days, _) in windows.items():
            info = dict(meta, months=months)
            if action:
                exposure.append(
                    dict(info, h=h, **_gate_exposure(route[ix], codes[ix], gate, leaves_with_update, h))
                )
            if not len(ix):
                continue
            vals = score_curves(prediction[ix], edges, days, time[ix], event[ix])
            frame = _score_rows(rows, ix, days, vals, year, months, method)
            weekly.append(frame)
            if method == BASE:
                max_archived_score_error = max(
                    max_archived_score_error, _score_regression(frame, base_weekly[base_weekly.months.eq(months)])
                )
            sample = np.unique(np.linspace(0, len(ix) - 1, 29, dtype=int))
            direct = direct_loss(prediction[ix[sample]], edges, days[sample], time[ix[sample]], event[ix[sample]])
            score_error = _max_error(direct, vals[0][sample, :3])
            _require(score_error < SCORE_TOLERANCE, f"An independent integral differs for {method}.")
            max_direct_score_error = max(max_direct_score_error, score_error)
            company = frame.groupby("code", sort=True)[[f"{m}_{s}" for m in METRICS for s in STATES]].mean()
            means = company.mean()
            scores.extend(
                dict(
                    info,
                    state=state,
                    companies=len(company),
                    weeks=len(frame),
                    **{m: float(means[f"{m}_{state}"]) for m in METRICS},
                )
                for state in STATES
            )
            if action:
                pieces, summary, identity_error, scale_error = _loss_decomposition(
                    base_prediction[ix], prediction[ix], unit[ix], edges, days, time[ix], event[ix],
                    vals[0] - base_losses[months], codes[ix], h, info,
                )
                company_decomposition.append(pieces)
                decomposition.extend(summary)
                max_identity_error = max(max_identity_error, identity_error)
                max_normalization_error = max(max_normalization_error, scale_error)
        _require(
            method != BASE or sum(map(len, weekly)) == len(base_weekly),
            "The archived baseline has additional scoring rows.",
        )
        pd.concat(weekly, ignore_index=True).to_parquet(
            stage / f"private/scores_{year}_{method}.parquet", index=False
        )

    pd.concat(company_decomposition, ignore_index=True).to_parquet(
        stage / "private/company_loss_decomposition.parquet", index=False
    )
    for name, records in (
        ("scores", scores),
        ("maturity", maturity),
        ("structural_verification", structural),
        ("loss_decomposition", decomposition),
        ("gate_exposure", exposure),
    ):
        csv(stage / f"results/{name}.csv", records)

    verification = {
        "status": "passed",
        "year": year,
        "primary_D_identity_leaf_and_forest": True,
        "baseline_prediction_bitwise_regression": True,
        "pooled_prediction_bitwise_regression": True,
        "old_protected_and_curve_routes_matched": True,
        "canonical_row_ids": row_id_checks,
        "product_reference_matches_frozen_baseline": True,
        "max_equal_tree_average_error": max_routing_error,
        "max_q2_error": max(
            max(r["reconstruction_error"], r["component_error"], r["time_zero_error"])
            for r in structural
        ),
        "q_max": max(r["q_max"] for r in structural),
        "trees": 96,
        "explanation_grid_starts_at_day": 0,
        "evaluation_weeks": len(rows),
        "evaluation_companies": int(rows.code.nunique()),
    }
    js(stage / "audit/verification.json", verification)
    js(
        stage / "audit/score_check.json",
        {
            "status": "passed",
            "baseline_weekly_score_rows_matched": True,
            "max_archived_baseline_score_error": max_archived_score_error,
            "max_score_direct_integral_error": max_direct_score_error,
            "max_loss_decomposition_identity_error": max_identity_error,
            "max_step_normalization_error": max_normalization_error,
            "inside_week_integral_normalized_by_scored_days": True,
            "company_equal_after_week_mean": True,
            "descriptive_direction_diagnostics": True,
            "used_evaluation_for_selection": False,
            "maturity": maturity,
        },
    )
    entrypoint = {
        "status": "passed",
        "year": year,
        "evaluation_started_at_utc": started.isoformat(),
        "evaluation_finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "locked_at_utc": lock["locked_at_utc"],
        "selection_lock_sha256": lock_digest,
        "model_sha256": lock["years"][str(year)]["model_sha256"],
        "all_year_models_locked_before_evaluation": True,
        "no_test_company_in_predeployment": True,
        "retrospective": True,
        "forests_trained": 0,
        "frozen_forest_members_loaded": len(forests),
        "methods": methods,
        "method_directions": dict(zip(methods, directions.tolist())),
        "weeks": len(rows),
        "companies": int(rows.code.nunique()),
        "max_q2_error": verification["max_q2_error"],
        "max_loss_decomposition_identity_error": max_identity_error,
    }
    js(stage / "audit/full_entrypoint.json", entrypoint)
    return entrypoint


def evaluate_year(v1_root, curve_run, protected_run, cache_dir, out, year):
    """Verify the all-year selection lock, then evaluate one annual model."""
    v1_root, curve_run, protected_run, cache_dir, out = map(
        Path, (v1_root, curve_run, protected_run, cache_dir, out)
    )
    year = int(year)
    lock, lock_digest = _verify_lock(out, year)
    if cache_dir.name != f"year_{year}" and not (cache_dir / "private/development.npz").is_file():
        cache_dir = cache_dir / f"year_{year}"
    with TemporaryDirectory(prefix=".outer-evaluation-", dir=out) as tmp:
        stage = Path(tmp)
        for section in ("private", "results", "audit"):
            (stage / section).mkdir(mode=0o700)
        result = _evaluate(
            v1_root, curve_run, protected_run, cache_dir, out, stage, year, lock, lock_digest
        )
        _, end_lock_digest = _verify_lock(out, year)
        _require(end_lock_digest == lock_digest, "The selection lock changed during evaluation.")
        # Publish the success record after the predictions, scores and checks are in place.
        for section in ("private", "results", "audit"):
            (out / section).mkdir(mode=0o700, exist_ok=True)
            for artifact in (stage / section).iterdir():
                if artifact.name != "full_entrypoint.json":
                    artifact.replace(out / section / artifact.name)
        (stage / "audit/full_entrypoint.json").replace(out / "audit/full_entrypoint.json")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v1-root", type=Path, required=True)
    parser.add_argument("--curve-run", type=Path, required=True)
    parser.add_argument("--protected-run", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--year", type=int, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            evaluate_year(args.v1_root, args.curve_run, args.protected_run, args.cache_dir, args.out, args.year)
        ),
        flush=True,
    )
