"""Re-score a fixed historical leaf action in its company-OOB forest context."""

import argparse
import hashlib
import json
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "er_curve"))
from audit import direct_loss
from common import CFG, STATES, digest, groups, hashed, js
from run import fload, inputs, route_forests
from mixture import score_curves


STEP = .25
TREES = 96
TINIEST_ENERGY = np.finfo(float).eps ** 2
TOL = 1e-10
YEARS = (2023, 2024, 2025)
BACKGROUNDS = ("context", "bridge")
KEYS = ["leaf", "panel", "code"]
MAIN_CACHE = (
    "private/development.npz", "private/leaf_company_gains.parquet",
    "private/leaf_panel_gains.parquet", "audit/data_adapter.json",
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _json(path):
    return json.loads(path.read_text())


def _fingerprint(records):
    return hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()


def _registration(out, main):
    protocol_path = HERE / "protocol.json"
    bridge_path = HERE / "bridge_protocol.json"
    registration_path = out.parent.parent / "audit/registered_protocol.json"
    bridge_registration_path = out.parent.parent / "audit/bridge_registration.json"
    freeze_path = out.parent.parent / "audit/cache_source_freeze.json"
    record = _json(registration_path)
    protocol = _json(protocol_path)
    bridge_registration = _json(bridge_registration_path)
    bridge_protocol = _json(bridge_path)
    lock = main / "audit/selection_locked.json"
    comparison = main / "compare/paired_comparisons.csv"
    _require(
        protocol == record["protocol"] and digest(protocol_path) == record["protocol_sha256"]
        and protocol["experiment_id"] == "E06" and protocol["direction"] == "linear"
        and protocol["h"] == STEP and tuple(protocol["years"]) == YEARS
        and digest(lock) == record["main_model_lock_sha256"]
        and digest(comparison) == record["main_comparison_sha256"]
        and record["main_results_already_viewed"],
        "E06 registration or its frozen main anchors changed.",
    )
    _require(
        bridge_protocol == bridge_registration["protocol"]
        and digest(bridge_path) == bridge_registration["source_sha256"]
        and bridge_protocol["experiment_id"] == "E06" and bridge_protocol["h"] == STEP
        and bridge_protocol["trees"] == TREES
        and bridge_registration["parent_registration_sha256"] == digest(registration_path)
        and bridge_registration["main_model_lock_sha256"] == digest(lock),
        "E06 same-small-step bridge registration changed.",
    )
    covered = set()
    for item in _json(freeze_path)["files"]:
        path = HERE / item["path"]
        if not path.is_file():
            path = REPO / item["path"]
        path = path.resolve()
        _require(
            path.is_relative_to(REPO) and path.is_file() and digest(path) == item["sha256"],
            f"E06 cache source changed: {item['path']}",
        )
        covered.add(path)
    _require(
        {Path(__file__).resolve(), protocol_path, bridge_path} <= covered,
        "E06 cache and both protocol source freezes are required.",
    )
    tracked = {p: digest(p) for p in (
        Path(__file__).resolve(), protocol_path, bridge_path, registration_path, bridge_registration_path,
        freeze_path, lock, comparison,
    )}
    record["bridge_protocol_sha256"] = tracked[bridge_path]
    record["bridge_registration_sha256"] = tracked[bridge_registration_path]
    return tracked, record


def _main_lineage(main, curve, v1, year, tracked):
    annual = main / f"year_{year}"
    old_cache = main / f"cache/year_{year}"
    lock_path = annual / "audit/selection_locked.json"
    audit_path = annual / "audit/development.json"
    annual_lock, development = _json(lock_path), _json(audit_path)
    global_lock = _json(main / "audit/selection_locked.json")
    _require(
        global_lock["status"] == annual_lock["status"] == "locked"
        and annual_lock["year"] == development["year"] == year
        and development["status"] == "passed" and development["development_and_oob_disjoint"]
        and not development["test_labels_opened"]
        and digest(lock_path) == global_lock["years"][str(year)]["annual_lock_sha256"]
        and digest(audit_path) == annual_lock["development_sha256"],
        "Main development cache lacks the expected frozen annual lineage.",
    )
    tracked.update({p: digest(p) for p in (lock_path, audit_path)})
    for name in MAIN_CACHE:
        p = old_cache / name
        tracked[p] = digest(p)
        _require(tracked[p] == development["cache_sha256"][name], f"Main cache changed: {name}")

    hash_path = old_cache / "private/input_hashes.json"
    main_audit = _json(old_cache / "audit/data_adapter.json")
    records = _json(hash_path)["records"]
    _require(
        main_audit["status"] == "passed" and main_audit["year"] == year
        and not main_audit["test_labels_opened"] and main_audit["inputs_unchanged"]
        and main_audit["input_fingerprint"] == _fingerprint(records),
        "Main historical input manifest differs from its audit.",
    )
    tracked[hash_path] = digest(hash_path)
    by_key = {(r["source"], r["path"]): (r["bytes"], r["sha256"]) for r in records}
    ctx = f"contexts/{year}_full"
    source_paths = {
        "v1": [f"baseline/data/{year}_train.npz", f"baseline/data/{year}_train_rows.parquet"],
        "curve": [
            f"{ctx}/private/roles.npz",
            *(f"{ctx}/private/models/seed{s}.npz" for s in CFG["seeds"]),
        ],
    }
    for key, paths in source_paths.items():
        for relative in paths:
            path = {"v1": v1, "curve": curve}[key] / relative
            tracked[path] = digest(path)
            _require((path.stat().st_size, tracked[path]) == by_key[key, relative],
                     f"Historical source differs from main: {key}/{relative}")
    return old_cache, curve / ctx, main_audit


def _load_main(old_cache, main_audit):
    with np.load(old_cache / "private/development.npz", allow_pickle=False) as source:
        keys = (
            "B", "T", "edges", "row_ids", "routes", "codes", "X_reference",
            "leaf_seed", "leaf_tree", "leaf_node",
        )
        dev = {key: source[key] for key in keys}
    B, T, edges = (dev[key] for key in ("B", "T", "edges"))
    _require(
        B.shape == T.shape == (main_audit["leaf_count"], len(edges), len(STATES) - 1)
        and np.array_equal(edges, np.arange(30, 30 * (len(edges) + 1), 30))
        and np.array_equal(B[..., 1], T[..., 1]),
        "Main cached B/T changed probability grid or protected delisting.",
    )
    _check_probability(B)
    _check_probability(T)
    filters = [("direction", "==", "linear"), ("h", "==", STEP)]
    company = pd.read_parquet(old_cache / "private/leaf_company_gains.parquet", filters=filters)
    panel = pd.read_parquet(old_cache / "private/leaf_panel_gains.parquet", filters=filters)
    _require(
        not company.duplicated(KEYS).any() and len(panel) == len(B) * 2
        and not panel.duplicated(["leaf", "panel"]).any()
        and company.direction.eq("linear").all() and company.h.eq(STEP).all()
        and panel.direction.eq("linear").all() and panel.h.eq(STEP).all()
        and set(company.code).isdisjoint(dev["codes"]),
        "Main leaf, panel or development roles do not match the frozen action table.",
    )
    return dev, company, panel


def _historical_routes(v1, ctx, year, dev):
    source, rows, cap = inputs(v1, year)
    role = rows.code.map(groups(rows, year).set_index("code").role).to_numpy()
    train = role == "train"
    certify = role == "certify"
    all_codes, train_ci = np.unique(source["groups"][train], return_inverse=True)
    with np.load(ctx / "private/roles.npz", allow_pickle=False) as roles:
        _require(
            np.array_equal(roles["training_row_ids"], source["row_ids"][train])
            and np.array_equal(roles["training_companies"], all_codes)
            and set(roles["outer_certify"]) == set(source["groups"][certify])
            and set(roles["outer_tune"]) == set(source["groups"][role == "tune"]),
            "Archived company and week roles changed.",
        )
    _require(
        np.array_equal(dev["X_reference"], source["X_B"][train], equal_nan=True)
        and np.array_equal(dev["codes"], source["groups"][certify])
        and np.array_equal(dev["row_ids"], source["row_ids"][certify].astype(str)),
        "Main train reference or old-certify row identity changed.",
    )
    forests = fload(ctx)
    _require(np.array_equal(dev["routes"], route_forests(forests, source["X_B"][certify])),
             "Frozen old-certify routes disagree.")
    is_recent = rows.entry_year.to_numpy()[train] >= year - 3
    recent_rows = np.flatnonzero(train)[is_recent]
    ci = train_ci[is_recent]
    X = source["X_B"][recent_rows]
    routes, masks, locations = [], [], []
    offset = 0
    for seed, forest in zip(CFG["seeds"], forests, strict=True):
        _require(np.array_equal(forest.company_ids_, all_codes), f"Bootstrap company columns changed for {seed}.")
        counts = forest.bootstrap_counts_
        _require(counts.shape == (32, len(all_codes)) and np.issubdtype(counts.dtype, np.integer),
                 f"Unexpected bootstrap dimensions for {seed}.")
        for tree, count in enumerate(counts):
            rng = np.random.default_rng(np.random.SeedSequence([seed, tree, 0]))
            replay = np.bincount(rng.integers(len(all_codes), size=len(all_codes)), minlength=len(all_codes))
            _require(np.array_equal(count, replay), f"Bootstrap membership differs at seed {seed}, tree {tree}.")
        part, _, leaf_map = forest.leaf_encoding(X)
        routes.append(part + offset)
        masks.append(counts.T == 0)
        locations.extend((seed, int(t), int(node)) for t, node in leaf_map)
        offset += len(leaf_map)
    routes = np.concatenate(routes, axis=1)
    oob_by_company = np.concatenate(masks, axis=1)
    _require(
        routes.shape == (len(recent_rows), TREES)
        and np.array_equal(locations, np.column_stack([dev[key] for key in ("leaf_seed", "leaf_tree", "leaf_node")]))
        and np.all((routes >= 0) & (routes < len(locations)))
        and np.array_equal(
            np.asarray(locations)[routes, :2],
            np.broadcast_to(
                np.column_stack([np.repeat(CFG["seeds"], 32), np.tile(np.arange(32), len(CFG["seeds"]))]),
                (*routes.shape, 2),
            ),
        ),
        "Main frozen leaf columns, member order or route indices changed.",
    )
    oob_counts = oob_by_company.sum(axis=1)
    _require((oob_counts > 0).all(), "At least one historical company has no OOB tree.")
    week = dict(
        routes=routes,
        oob=oob_by_company[ci],
        oob_counts=oob_counts[ci],
        code=source["groups"][recent_rows],
        panel=hashed(all_codes, CFG["shared_panel_key"], 2)[ci],
        time=source["time"][recent_rows],
        event=source["event"][recent_rows],
        horizon=np.minimum(cap[recent_rows], dev["edges"][-1]),
    )
    _require(
        np.isfinite(week["horizon"]).all() and np.all(week["horizon"] >= 0)
        and not np.any((week["event"] == 0) & (week["time"] < week["horizon"] - 1e-8))
        and set(week["code"]).isdisjoint(dev["codes"]),
        "Unsupported scoring widths or historical/development company overlap.",
    )
    return week, oob_counts, oob_counts[np.unique(ci)]


def _check_probability(P):
    _require(
        np.isfinite(P).all() and np.min(P) >= -1e-12 and np.max(P) <= 1 + 1e-12
        and np.abs(P.sum(axis=-1) - 1).max() < 1e-12
        and np.diff(P[..., 1:], axis=-2).min(initial=0.) >= -1e-12
        and np.diff(P[..., 0], axis=-1).max(initial=0.) <= 1e-12,
        "An OOB context or single-leaf replacement is not a coherent probability curve.",
    )


def _background(B, routes, oob, m):
    """Never index the leaf coefficients of an in-bag tree for that company."""
    _require(
        routes.shape == oob.shape and len(m) == len(routes)
        and np.array_equal(oob.sum(axis=1), m) and np.all(m > 0),
        "The historical OOB forest must contain at least one true OOB tree per company.",
    )
    prediction = np.zeros((len(routes), *B.shape[1:]), dtype=float)
    for tree in range(routes.shape[1]):
        rows = np.flatnonzero(oob[:, tree])
        prediction[rows] += B[routes[rows, tree]]
    prediction /= m[:, None, None]
    _check_probability(prediction)
    return prediction


def _direct_check(prediction, loss, edges, horizon, time, event, rng):
    take = np.unique(np.r_[0, len(prediction) - 1, rng.integers(len(prediction), size=min(5, len(prediction)))])
    d = direct_loss(prediction[take], edges, horizon[take], time[take], event[take])
    err = float(np.abs(loss[take] - np.column_stack([d, d.sum(axis=1)])).max())
    _require(err < TOL, "Independent exact time integral disagrees with the OOB-context score.")
    return err


def _mean(a, ci, counts):
    output = np.full((len(counts), a.shape[1]), np.nan)
    valid = counts > 0
    for k in range(a.shape[1]):
        totals = np.bincount(ci, weights=a[:, k], minlength=len(counts))
        output[valid, k] = totals[valid] / counts[valid]
    return output


def _score_leaf(B, T, edges, week, rows, context, baseline_loss, rng):
    codes, first, ci = np.unique(week["code"][rows], return_index=True, return_inverse=True)
    teams = week["panel"][rows]
    m = week["oob_counts"][rows]
    _require(
        np.array_equal(teams[first][ci], teams) and np.array_equal(m[first][ci], m)
        and np.all(m * STEP / TREES <= 1),
        "Within-company OOB count or panel assignment changed, or action exceeds its OOB coefficient.",
    )
    n_weeks = np.bincount(ci, minlength=len(codes))
    valid = week["horizon"][rows] > 0
    n_scored = np.bincount(ci[valid], minlength=len(codes))
    scored = rows[valid]
    horizon, time, event = (week[key][scored] for key in ("horizon", "time", "event"))
    delta = T - B
    width = np.maximum(0, np.minimum(horizon[:, None], np.r_[edges[1:], edges[-1]]) - edges)
    energy = width @ np.sum(delta * delta, axis=1)
    old_loss = baseline_loss[scored]
    context_base = context[scored]
    leaf_base = np.broadcast_to(B, context_base.shape)
    bridge_update = leaf_base + (STEP / TREES) * delta
    context_update = context_base + (STEP / TREES) * delta
    integral_error = 0.
    if len(scored):
        for original, updated in [(context_base, context_update), (leaf_base, bridge_update)]:
            _check_probability(updated)
            _require(np.array_equal(updated[..., 1], original[..., 1]), "Single-leaf action changes delisting.")
        new_loss = score_curves(context_update, edges, horizon, time, event)[0]
        bridge_B = score_curves(leaf_base, edges, horizon, time, event)[0]
        bridge_U = score_curves(bridge_update, edges, horizon, time, event)[0]
        main_U = score_curves(leaf_base + STEP * delta, edges, horizon, time, event)[0]
        integral_error = max(
            _direct_check(pred, loss, edges, horizon, time, event, rng)
            for pred, loss in [
                (context_update, new_loss), (leaf_base, bridge_B), (bridge_update, bridge_U),
                (leaf_base + STEP * delta, main_U),
            ]
        )
    else:
        new_loss, bridge_B, bridge_U, main_U = [np.empty_like(old_loss) for _ in range(4)]
    context_g, bridge_g, main_g = old_loss - new_loss, bridge_B - bridge_U, bridge_B - main_U
    for gain in (context_g, bridge_g, main_g):
        _require((gain[:, 1] == 0).all() and (gain[energy == 0] == 0).all(),
                 "A fixed delisting or unobservable action has nonzero weekly gain.")

    normalized_width = width / horizon[:, None]
    q_states = normalized_width @ (delta * delta)
    q = np.column_stack([q_states, q_states.sum(axis=1)])
    curvature = STEP ** 2 * (1 - 1 / TREES) * q
    background_states = 2 * STEP * np.einsum("wh,whs,hs->ws", normalized_width, leaf_base - context_base, delta)
    background = np.column_stack([background_states, background_states.sum(axis=1)])
    curvature_error = float(np.abs(TREES * bridge_g - main_g - curvature).max(initial=0.))
    background_error = float(np.abs(TREES * (context_g - bridge_g) - background).max(initial=0.))
    _require(max(curvature_error, background_error) < TOL,
             "Normalized weekly Q or the independently integrated background effect disagrees.")

    attributes = _mean(np.column_stack([horizon, energy]), ci[valid], n_scored)
    result = dict(
        code=codes, panel=teams[first], n_oob_trees=m[first],
        n_weeks=n_weeks, n_weeks_scorable=n_scored, scorable=n_scored > 0,
        horizon_mean=attributes[:, 0], action_energy=attributes[:, 1],
        action_evaluable=attributes[:, 1] > 0,
        nearzero_action=(attributes[:, 1] > 0) & (attributes[:, 1] <= TINIEST_ENERGY),
    )
    for prefix, values in [
        ("q_normalized", q), ("curvature_component", curvature), ("background_component", background),
        ("g_main_recomputed", main_g),
    ]:
        mean = _mean(values, ci[valid], n_scored)
        result.update({f"{prefix}_{state}": mean[:, i] for i, state in enumerate(STATES)})
    frames = []
    for name, g, loss_B, loss_U in [
        ("context", context_g, old_loss, new_loss), ("bridge", bridge_g, bridge_B, bridge_U),
    ]:
        data = {**result, "background": name}
        for prefix, values in [("loss_B", loss_B), ("loss_U", loss_U), ("g_raw", g)]:
            mean = _mean(values, ci[valid], n_scored)
            data.update({f"{prefix}_{state}": mean[:, i] for i, state in enumerate(STATES)})
        for state in STATES:
            data[f"g_{state}"] = TREES * data[f"g_raw_{state}"]
        frames.append(pd.DataFrame(data))
    return pd.concat(frames, ignore_index=True), {
        "max_independent_direct_integral_error": integral_error,
        "max_weekly_normalized_curvature_error": curvature_error,
        "max_weekly_background_effect_error": background_error,
    }


def _company_evidence(dev, week):
    routes, oob, m = (week[key] for key in ("routes", "oob", "oob_counts"))
    B, T, edges = (dev[key] for key in ("B", "T", "edges"))
    background = _background(B, routes, oob, m)
    rng = np.random.default_rng(20261205)
    probe = np.unique(np.r_[0, len(routes) - 1, rng.integers(len(routes), size=43)])
    direct = np.stack([B[routes[i, oob[i]]].mean(axis=0) for i in probe])
    background_error = float(np.abs(background[probe] - direct).max())
    _require(background_error < TOL, "OOB-only forest average disagrees with direct member averaging.")
    valid = week["horizon"] > 0
    h, t, j = (week[key][valid] for key in ("horizon", "time", "event"))
    baseline_loss = np.full((len(routes), len(STATES)), np.nan)
    baseline_loss[valid] = score_curves(background[valid], edges, h, t, j)[0]
    checks = dict(
        max_oob_background_reconstruction_error=background_error,
        max_independent_direct_integral_error=_direct_check(background[valid], baseline_loss[valid], edges, h, t, j, rng),
        max_weekly_normalized_curvature_error=0., max_weekly_background_effect_error=0.,
    )
    effective_pairs = 0
    result = []
    for leaf, (seed, tree, node) in enumerate(zip(dev["leaf_seed"], dev["leaf_tree"], dev["leaf_node"], strict=True)):
        column = CFG["seeds"].index(seed) * 32 + tree
        rows = np.flatnonzero((routes[:, column] == leaf) & oob[:, column])
        if not len(rows):
            continue
        _require(oob[rows, column].all(), f"An action leaf belongs to an in-bag tree: {leaf}.")
        effective_pairs += len(rows)
        frame, scores = _score_leaf(B[leaf], T[leaf], edges, week, rows, background, baseline_loss, rng)
        result.append(frame.assign(
            direction="linear", h=STEP, leaf=leaf, seed=seed, tree=tree, node=node,
            candidate_same=bool(np.array_equal(B[leaf], T[leaf])),
        ))
        for name, error in scores.items():
            checks[name] = max(checks[name], error)
    _require(effective_pairs == int(oob.sum()), "OOB routes did not partition all historical company-week/tree pairs.")
    return pd.concat(result, ignore_index=True), {**checks, "historical_oob_week_tree_pairs": effective_pairs}


def _attach_main_one(company, main_company):
    exact = [
        "seed", "tree", "node", "candidate_same", "n_weeks", "n_weeks_scorable",
        "scorable", "action_evaluable", "nearzero_action",
    ]
    continuous = ["horizon_mean", "action_energy"]
    gains = [f"g_{state}" for state in STATES]
    old = main_company.set_index(KEYS).sort_index()
    new = company.set_index(KEYS).sort_index()
    _require(new.index.is_unique and old.index.equals(new.index), "E06 company, leaf, or panel membership changed.")
    for name in exact:
        _require(np.array_equal(new[name], old[name]), f"E06 differs from the main sample field {name}.")
    for name in continuous:
        _require(np.allclose(new[name], old[name], rtol=0, atol=TOL, equal_nan=True),
                 f"E06 differs from the main scoring support field {name}.")
    for key, state in zip(gains, STATES, strict=True):
        regenerated = new.pop(f"g_main_recomputed_{state}")
        _require(
            np.allclose(regenerated, old[key], rtol=0, atol=TOL, equal_nan=True),
            f"Direct recomputation of the standard main leaf gain differs for {state}.",
        )
        new[f"g_main_{state}"] = old[key]
    return new.reset_index()


def _panel_summary_one(company, main_panel, background):
    keys = ["leaf", "panel"]
    old = main_panel.set_index(keys).sort_index()
    raw = [f"g_raw_{state}" for state in STATES]
    old_g = [f"g_main_{state}" for state in STATES]
    all_rows = company.groupby(keys, sort=True)
    summaries = all_rows.agg(
        n_present=("code", "size"), n_scorable=("scorable", "sum"),
        n_action=("action_evaluable", "sum"), n_nearzero_action=("nearzero_action", "sum"),
        weeks_present=("n_weeks", "sum"), weeks_scorable=("n_weeks_scorable", "sum"),
    ).reindex(old.index).fillna(0).astype(int)
    _require(np.array_equal(summaries, old[summaries.columns]), "E06 per-panel sample counts changed.")
    eligible = company.loc[company.action_evaluable].groupby(keys, sort=True)
    scorable = company.loc[company.scorable].groupby(keys, sort=True)
    moments = pd.concat([
        eligible[raw].mean().rename(columns={c: c.replace("g_", "mean_") for c in raw}),
        eligible[raw].std(ddof=1).rename(columns={c: c.replace("g_", "std_") for c in raw}),
        eligible[old_g].mean().rename(columns={c: c.replace("g_", "mean_") for c in old_g}),
        eligible[old_g].std(ddof=1).rename(columns={c: c.replace("g_", "std_") for c in old_g}),
        scorable[raw].mean().rename(columns={c: c.replace("g_", "mean_all_") for c in raw}),
        eligible.action_energy.mean().rename("mean_action_energy"),
        eligible[[f"q_normalized_{s}" for s in STATES]].mean(),
        eligible[[f"curvature_component_{s}" for s in STATES]].mean(),
        eligible[[f"background_component_{s}" for s in STATES]].mean(),
    ], axis=1).reindex(old.index)
    for state in STATES:
        for metric in ("mean", "std"):
            _require(
                np.allclose(moments[f"{metric}_main_{state}"], old[f"{metric}_{state}"],
                            rtol=0, atol=TOL, equal_nan=True),
                f"Reconstructed main panel {metric} differs for {state}.",
            )
            moments[f"{metric}_{state}"] = TREES * moments[f"{metric}_raw_{state}"]
        moments[f"mean_all_{state}"] = TREES * moments[f"mean_all_raw_{state}"]
    out = pd.concat([old[["direction", "h", "seed", "tree", "node", "candidate_same"]], summaries, moments], axis=1)
    out["background"] = background
    out["n_all"] = out.n_scorable
    out["evaluable"] = out.n_action > 0
    out["noinfo"] = ~out.evaluable
    out["exact_zero_mean"] = out.evaluable & out.mean_joint.eq(0.0)
    return out.reset_index()


def _correlation(x, y):
    if len(x) < 2 or not np.ptp(x) or not np.ptp(y):
        return np.nan, np.nan
    return np.corrcoef(x, y)[0, 1], np.corrcoef(pd.Series(x).rank(), pd.Series(y).rank())[0, 1]


def _public_summary(year, company, panel, background):
    rows = []
    samples = [
        ("company_leaf", "all_scorable", company[company.scorable], "g"),
        ("company_leaf", "action_supported", company[company.action_evaluable], "g"),
        ("leaf_panel", "action_supported", panel[panel.n_action > 0], "mean"),
    ]
    for unit, support, frame, prefix in samples:
        for state in STATES:
            x = frame[f"{prefix}_main_{state}"].to_numpy()
            raw = frame[f"{prefix}_raw_{state}"].to_numpy()
            y = frame[f"{prefix}_{state}"].to_numpy()
            _require(np.isfinite(np.r_[x, raw, y]).all(), "Comparable OOB gain rows are nonfinite.")
            pearson, spearman = _correlation(x, y)
            rows.append(dict(
                year=year, direction="linear", h=STEP, background=background, unit=unit, support=support, state=state,
                observations=len(x), distinct_companies=frame.code.nunique() if unit == "company_leaf" else np.nan,
                main_mean=float(x.mean()) if len(x) else np.nan,
                context_raw_mean=float(raw.mean()) if len(x) else np.nan,
                context_scaled_mean=float(y.mean()) if len(x) else np.nan,
                main_positive=int((x > 0).sum()), main_negative=int((x < 0).sum()), main_zero=int((x == 0).sum()),
                context_positive=int((y > 0).sum()), context_negative=int((y < 0).sum()),
                context_zero=int((y == 0).sum()),
                same_sign=int((np.sign(x) == np.sign(y)).sum()),
                opposite_nonzero_sign=int(((np.sign(x) * np.sign(y)) < 0).sum()),
                pearson=pearson, spearman=spearman,
            ))
    return pd.DataFrame(rows)


def _public_decomposition(year, frames):
    rows = []
    for unit, scope, context, bridge, key, prefix in frames:
        c = context.set_index(key).sort_index()
        b = bridge.set_index(key).sort_index()
        _require(c.index.equals(b.index), "Bridge and context paired rows differ.")
        for state in STATES:
            x, y, main = c[f"{prefix}_{state}"], b[f"{prefix}_{state}"], c[f"{prefix}_main_{state}"]
            curve, background = c[f"curvature_component_{state}"], c[f"background_component_{state}"]
            _require(np.allclose(y - main, curve, rtol=0, atol=TOL) and
                     np.allclose(x - y, background, rtol=0, atol=TOL),
                     f"Marginal curvature/background identities do not aggregate for {unit} {state}.")
            rows.append(dict(
                year=year, direction="linear", h=STEP, unit=unit, support=scope, state=state,
                observations=len(c), distinct_companies=context.code.nunique() if unit == "company_leaf" else np.nan,
                mean_main=main.mean(), mean_bridge=y.mean(), mean_context=x.mean(),
                mean_normalized_q=c[f"q_normalized_{state}"].mean(),
                mean_bridge_minus_main=(y - main).mean(), mean_curvature_component=curve.mean(),
                mean_context_minus_bridge=(x - y).mean(), mean_background_component=background.mean(),
                mean_context_minus_main=(x - main).mean(),
                context_vs_bridge_opposite_nonzero_sign=int(((np.sign(x) * np.sign(y)) < 0).sum()),
                bridge_vs_main_opposite_nonzero_sign=int(((np.sign(y) * np.sign(main)) < 0).sum()),
                background_negative=int((background < 0).sum()),
                background_positive=int((background > 0).sum()),
                background_zero=int((background == 0).sum()),
            ))
    return pd.DataFrame(rows)


def build_year(main_run, curve_run, v1_root, out, year):
    """Create one new E06 annual cache, after its protocol and source have been frozen."""
    main, curve, v1, out = (Path(p).resolve() for p in (main_run, curve_run, v1_root, out))
    _require(year in YEARS and out.name == f"year_{year}" and not out.exists(),
             "Expected a new E06 cache/year_YYYY directory.")
    _require(
        not any(out == p or p in out.parents for p in (main / "cache", curve, v1)),
        "E06 output must be separate from the frozen inputs.",
    )
    tracked, registration = _registration(out, main)
    old_cache, context, main_audit = _main_lineage(main, curve, v1, year, tracked)
    dev, main_company, main_panel = _load_main(old_cache, main_audit)
    week, all_m, recent_m = _historical_routes(v1, context, year, dev)
    company, checks = _company_evidence(dev, week)
    companies, panels, summaries = {}, {}, []
    for name in BACKGROUNDS:
        companies[name] = _attach_main_one(company[company.background.eq(name)], main_company)
        panels[name] = _panel_summary_one(companies[name], main_panel, name)
        summaries.append(_public_summary(year, companies[name], panels[name], name))
    company = pd.concat(companies.values(), ignore_index=True)
    panel = pd.concat(panels.values(), ignore_index=True)
    public = pd.concat(summaries, ignore_index=True)
    c, b = (companies[name] for name in BACKGROUNDS)
    cp, bp = (panels[name] for name in BACKGROUNDS)
    decomposition = _public_decomposition(year, [
        ("company_leaf", "all_scorable", c[c.scorable], b[b.scorable], KEYS, "g"),
        ("company_leaf", "action_supported", c[c.action_evaluable], b[b.action_evaluable], KEYS, "g"),
        ("leaf_panel", "action_supported", cp[cp.n_action > 0], bp[bp.n_action > 0], ["leaf", "panel"], "mean"),
    ])
    tree_counts = pd.DataFrame([
        dict(year=year, cohort=label, oob_trees=int(m), companies=int(n))
        for label, counts in [("all_modeling", all_m), ("recent_modeling", recent_m)]
        for m, n in zip(*np.unique(counts, return_counts=True), strict=True)
    ])

    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f".{out.name}.", dir=out.parent) as directory:
        stage = Path(directory) / out.name
        stage.mkdir(mode=0o700)
        for name in ("private", "audit", "results"):
            (stage / name).mkdir(mode=0o700 if name == "private" else 0o755)
        copyfile(old_cache / "private/development.npz", stage / "private/development.npz")
        company.to_parquet(stage / "private/company_gains.parquet", index=False)
        panel.to_parquet(stage / "private/panel_gains.parquet", index=False)
        public.to_csv(stage / "results/context_gain_summary.csv", index=False)
        decomposition.to_csv(stage / "results/context_bridge_decomposition.csv", index=False)
        tree_counts.to_csv(stage / "results/oob_tree_counts.csv", index=False)
        development_hash = tracked[old_cache / "private/development.npz"]
        _require(digest(stage / "private/development.npz") == development_hash, "Copied main development bytes differ.")
        _require(all(digest(path) == checksum for path, checksum in tracked.items()), "A frozen E06 input changed.")
        js(stage / "private/input_hashes.json",
           {"unchanged": True, "records": [{"path": str(p), "sha256": h} for p, h in tracked.items()]})
        js(stage / "audit/context_cache.json", dict(
            status="passed", year=year, direction="linear", h=STEP, main_run=str(main),
            source_number_trees=TREES, gain_scale_to_gate_units=TREES, backgrounds=list(BACKGROUNDS),
            bridge_protocol_sha256=registration["bridge_protocol_sha256"],
            bridge_registration_sha256=registration["bridge_registration_sha256"],
            protocol_sha256=registration["protocol_sha256"],
            main_selection_lock_sha256=registration["main_model_lock_sha256"],
            main_model_lock_sha256=registration["main_model_lock_sha256"],
            main_comparison_sha256=registration["main_comparison_sha256"],
            main_development_sha256=development_hash,
            main_company_gains_sha256=tracked[old_cache / "private/leaf_company_gains.parquet"],
            main_panel_gains_sha256=tracked[old_cache / "private/leaf_panel_gains.parquet"],
            original_membership_equal=True, original_action_support_equal=True,
            all_background_trees_company_oob=True, every_action_tree_in_its_company_oob_background=True,
            main_results_already_viewed=True, company_outcomes_entered_old_global_candidate_selection=True,
            evidence_is_conditional_training_summary=True, test_labels_opened=False, forests_trained=0,
            inputs_unchanged=True, input_files_checked_before_after=len(tracked),
            historical_recent_companies=len(recent_m), historical_recent_weeks=len(week["code"]),
            development_companies=main_audit["development_companies"],
            historical_oob_tree_count_min=int(recent_m.min()), historical_oob_tree_count_max=int(recent_m.max()),
            historical_oob_tree_count_median=float(np.median(recent_m)),
            company_leaf_rows=len(company), panel_leaf_rows=len(panel),
            company_leaf_rows_per_background=company.groupby("background").size().to_dict(),
            panel_leaf_rows_per_background=panel.groupby("background").size().to_dict(),
            company_leaf_action_rows=int(company.action_evaluable.sum()),
            panel_leaf_action_rows=int((panel.n_action > 0).sum()),
            **checks,
        ))
        _require(not out.exists(), f"E06 cache already exists: {out}")
        stage.rename(out)
    print(f"CONTEXT_CACHE_COMPLETE {year}: {len(company)} company-leaf rows", flush=True)
    return out


def selftest():
    edges = np.array([30., 60., 90.])
    B = np.array([
        [[.8, .1, .1], [.7, .15, .15], [.6, .2, .2]],
        [[.65, .05, .30], [.50, .10, .40], [.35, .15, .50]],
        [[.90, .08, .02], [.75, .12, .13], [.65, .14, .21]],
    ])
    T = B[0].copy()
    T[:, 0] -= .06
    T[:, 2] += .06
    routes = np.array([[0, 1, 2], [0, 1, 2], [0, 1, 2]])
    oob = np.array([[True, True, False], [True, True, False], [True, True, True]])
    m = oob.sum(axis=1)
    context = _background(B, routes, oob, m)
    reference = np.stack([(B[0] + B[1]) / 2, (B[0] + B[1]) / 2, B.mean(axis=0)])
    _require(np.array_equal(context, reference), "Synthetic OOB tree membership was ignored.")
    week = dict(
        code=np.array(["test_a", "test_a", "test_b"]), panel=np.array([0, 0, 1]), oob_counts=m,
        horizon=np.array([30., 67., 90.]), time=np.array([30., 52., 72.]), event=np.array([0, 2, 1]),
    )
    baseline = score_curves(context, edges, week["horizon"], week["time"], week["event"])[0]
    gains, checks = _score_leaf(B[0], T, edges, week, np.arange(3), context, baseline, np.random.default_rng(42))
    gain = gains[gains.background.eq("context")]
    direct_base = direct_loss(context, edges, week["horizon"], week["time"], week["event"])
    new_curves = []
    for row, oob_count in enumerate(m):
        chosen = np.flatnonzero(oob[row])
        replacement_weight = STEP / TREES
        prediction = (1 / oob_count - replacement_weight) * B[0] + replacement_weight * T
        for tree in chosen[1:]:
            prediction += B[tree] / oob_count
        new_curves.append(prediction)
    direct_new = direct_loss(np.asarray(new_curves), edges, week["horizon"], week["time"], week["event"])
    direct_gain = np.stack([(direct_base - direct_new)[:2].mean(axis=0), (direct_base - direct_new)[2]])
    direct_gain_error = float(np.abs(direct_gain - gain[[f"g_raw_{k}" for k in STATES[:3]]]).to_numpy().max())
    _require(
        direct_gain_error < TOL and np.array_equal(gain.g_joint, TREES * gain.g_raw_joint)
        and (gain.g_D == 0).all() and np.array_equal(gain.n_weeks, [2, 1]),
        "Synthetic company gains or fixed 96x unit conversion disagree.",
    )
    zero, _ = _score_leaf(B[0], B[0], edges, week, np.arange(3), context, baseline, np.random.default_rng(42))
    _require(not zero.action_evaluable.any() and (zero.g_raw_joint == 0).all(),
             "An identical synthetic action shows a gain or action support.")
    try:
        _background(B, routes, np.zeros_like(oob), np.zeros_like(m))
    except ValueError:
        pass
    else:
        raise AssertionError("A company without OOB trees must be rejected.")
    return dict(status="passed", synthetic=True, direct_gain_error=direct_gain_error, **checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("year")
    build.add_argument("--main-run", type=Path, required=True)
    build.add_argument("--curve-run", type=Path, required=True)
    build.add_argument("--v1-root", type=Path, required=True)
    build.add_argument("--out", type=Path, required=True)
    build.add_argument("--year", type=int, required=True)
    commands.add_parser("selftest")
    args = parser.parse_args()
    if args.command == "selftest":
        print(json.dumps(selftest(), ensure_ascii=False))
    else:
        build_year(args.main_run, args.curve_run, args.v1_root, args.out, args.year)
