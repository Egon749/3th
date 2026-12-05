"""Pair the locked E06 exploratory scores with the immutable main scores."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
if __package__ in (None, ""):
    sys.path.insert(0, str(HERE.parents[1]))

from research.er_action import compare as core


PROTOCOL_PATH = HERE / "protocol.json"
PROTOCOL = json.loads(PROTOCOL_PATH.read_text(encoding="utf-8"))
BRIDGE_PROTOCOL_PATH = HERE / "bridge_protocol.json"
YEARS = tuple(PROTOCOL["years"])
BASE = core.BASE
GLOBAL = "B_Global_h025"
COUNT = "C_Count_h025"
STRONG = ("D_Strong", "E_Strong")
BRIDGE = tuple(f"Bridge_{method}" for method in STRONG)
COMMON = (BASE, GLOBAL, COUNT)
MAIN_METHODS = (*COMMON, *STRONG)
CONTEXT_REQUIRED = (
    *MAIN_METHODS, "D_Pooled", "D_Strict", "E_ER", "E_Cautious", "Strict_at_E", "ER_at_Strict",
    "Strict_at_EStrong", "Canonical_ER", "Canonical_Strict", *BRIDGE, "Bridge_Canonical_ER", "Bridge_Canonical_Strict",
)
MAIN_PREFIX = "main::"
WITHIN_CONTEXT = (
    core.PRIMARY, ("E_ER", "D_Pooled"), ("E_ER", "Strict_at_E"), ("ER_at_Strict", "D_Strict"),
    ("E_Strong", "Strict_at_EStrong"), ("Canonical_ER", "Canonical_Strict"),
    ("Bridge_E_Strong", "Bridge_D_Strong"), ("Bridge_Canonical_ER", "Bridge_Canonical_Strict"),
    ("Canonical_ER", "Bridge_Canonical_ER"), ("Canonical_Strict", "Bridge_Canonical_Strict"),
    *zip(STRONG, BRIDGE),
    *((method, control) for method in (*STRONG, *BRIDGE) for control in (GLOBAL, COUNT)),
)
BETWEEN_RUNS = (
    *((method, MAIN_PREFIX + method) for method in MAIN_METHODS),
    *((method, MAIN_PREFIX + reference) for method, reference in zip(BRIDGE, STRONG)),
)
GATE_METHODS = (*STRONG, *BRIDGE, *(MAIN_PREFIX + method for method in STRONG))
BRIDGE_RESELECTION = (
    ("Bridge_E_Strong", "Bridge_D_Strong", "Bridge_E", "Bridge_D"),
    ("D_Strong", "Bridge_D_Strong", "D", "Bridge_D"),
    ("E_Strong", "Bridge_E_Strong", "E", "Bridge_E"),
)


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _timestamp(record, key):
    return datetime.fromisoformat(record[key])


def _choices(annual, year, methods):
    names = core._bootstrap_names(annual, year, methods)
    private = annual / "private"
    with np.load(private / "bootstrap_method_names.npz", allow_pickle=False) as archive:
        with np.load(private / "bootstrap_choices.npz", allow_pickle=False) as choices:
            candidates = choices["candidate_ids"]
            for family in ("Bridge_D", "Bridge_E"):
                selected, index = archive[family], choices[family]
                core._require(selected.shape == index.shape == (core.REPS,) and selected.dtype.kind == "U"
                              and np.isin(selected, methods).all() and index.dtype.kind in "iu"
                              and index.min() >= 0 and index.max() < len(candidates)
                              and pd.Series(selected).groupby(index).nunique().eq(1).all(),
                              f"Year {year} has invalid prelocked {family} bootstrap names.")
                names[family] = selected
    return names


def _load_locked(root, contextual):
    """Validate all years and the smaller context method registry before accessing scores."""
    path = root / "audit/selection_locked.json"
    sha, lock = core._digest(path), _json(path)
    time = _timestamp(lock, "locked_at_utc")
    core._require(lock.get("status") == "locked" and set(lock["years"]) == set(map(str, YEARS))
                  and time.tzinfo is not None, f"Incomplete all-year selection lock at {root}.")
    years = {}
    for year in YEARS:
        annual = root / f"year_{year}"
        hashes = lock["years"][str(year)]
        annual_lock = annual / "audit/selection_locked.json"
        annual_record = _json(annual_lock)
        core._require(annual_record.get("status") == "locked"
                      and core._digest(annual_lock) == hashes["annual_lock_sha256"]
                      and _timestamp(annual_record, "locked_at_utc") <= time,
                      f"Year {year} does not match the annual lock under {root}.")
        evaluated = _json(annual / "audit/full_entrypoint.json")
        core._require(evaluated.get("status") == "passed" and evaluated["year"] == year
                      and evaluated["selection_lock_sha256"] == sha and evaluated["model_sha256"] == hashes["model_sha256"]
                      and evaluated["all_year_models_locked_before_evaluation"]
                      and _timestamp(evaluated, "evaluation_started_at_utc") >= time,
                      f"Year {year} has no passing confirmed evaluation under {root}.")
        for name in ("verification", "score_check"):
            core._require(_json(annual / f"audit/{name}.json").get("status") == "passed",
                          f"Year {year} {name} did not pass under {root}.")
        archives = ("model", "development_scores", "bootstrap_choices", "bootstrap_method_names") if contextual else ("model",)
        for name in archives:
            archive = annual / f"private/{name}.npz"
            core._require(core._digest(archive) == hashes[f"{name}_sha256"],
                          f"Year {year} {name} does not match its lock under {root}.")
        with np.load(annual / "private/model.npz", allow_pickle=False) as model:
            names, report, edges = model["methods"].tolist(), model["report_method"], model["edges"]
            gates = model["leaf_gate"]
            gate_methods = (*STRONG, *BRIDGE) if contextual else STRONG
            missing = set(CONTEXT_REQUIRED if contextual else MAIN_METHODS) - {
                name for name, keep in zip(names, report) if keep
            }
            core._require(not missing, f"Missing comparison methods for {year} under {root}: {sorted(missing)}.")
            indices = [names.index(method) for method in gate_methods]
            core._require(np.all(model["same_action"][indices]) and np.all(model["direction"][indices] == PROTOCOL["direction"])
                          and np.all(model["h"][indices] == PROTOCOL["h"]),
                          f"Strong methods change the registered action at {root}, year {year}.")
        core._require(names == evaluated["methods"] and len(names) == len(set(names))
                      and all(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_]+", name) for name in names)
                      and report.dtype == np.bool_ and report.shape == (len(names),),
                      f"Method roster and evaluator receipt disagree for {year} under {root}.")
        reported = tuple(name for name, keep in zip(names, report) if keep)
        if years:
            core._require(set(reported) == set(years[YEARS[0]]["reported"]),
                          f"Reported method roster changed between years under {root}.")
        core._require(gates.ndim == 2 and len(gates) == len(names)
                      and np.isfinite(gates[indices]).all() and ((0 <= gates[indices]) & (gates[indices] <= 1)).all(),
                      f"Unusable strong-method gate data for {year} under {root}.")
        years[year] = dict(
            directory=annual, methods=names if contextual else MAIN_METHODS, reported=reported,
            edges=edges, gates={method: gates[i] for method, i in zip(gate_methods, indices)},
            evaluation_weeks=int(evaluated["weeks"]),
            choices=_choices(annual, year, names) if contextual else None,
        )
    return years, path, sha, lock


def _check_registration(main_root, context, main_sha, context_lock):
    main_audit_path = main_root / "compare/comparison_check.json"
    comparison = _json(main_audit_path)
    core._require(comparison.get("status") == "passed" and comparison.get("selection_lock_sha256") == main_sha,
                  "The immutable main comparison receipt does not match the main lock.")
    comparison_path = main_root / "compare/paired_comparisons.csv"
    comparison_sha = core._digest(comparison_path)
    protocol_sha = core._digest(PROTOCOL_PATH)
    registration_path = context / "audit/registered_protocol.json"
    registration = _json(registration_path)
    registration_sha = core._digest(registration_path)
    bridge_path = context / "audit/bridge_registration.json"
    bridge = _json(bridge_path)
    bridge_sha, bridge_protocol_sha = core._digest(bridge_path), core._digest(BRIDGE_PROTOCOL_PATH)
    core._require(
        registration.get("main_model_lock_sha256") == context_lock.get("main_model_lock_sha256") == main_sha
        and registration.get("main_comparison_sha256") == comparison_sha
        and registration.get("protocol_sha256") == context_lock.get("protocol_sha256") == protocol_sha
        and registration.get("protocol") == PROTOCOL and registration.get("main_results_already_viewed") is True
        and registration.get("context_data_computation_not_started") is True
        and registration_sha == context_lock.get("registered_protocol_sha256")
        and _timestamp(registration, "registered_at_utc") <= _timestamp(bridge, "registered_at_utc")
        <= _timestamp(context_lock, "locked_at_utc"),
        "E06 registration, main lineage or the context lock does not match.",
    )
    core._require(
        bridge.get("protocol") == _json(BRIDGE_PROTOCOL_PATH)
        and bridge.get("source_sha256") == context_lock.get("bridge_protocol_sha256") == bridge_protocol_sha
        and bridge.get("parent_registration_sha256") == registration_sha
        and bridge.get("main_model_lock_sha256") == main_sha
        and bridge.get("context_data_computation_not_started") is True
        and bridge_sha == context_lock.get("bridge_registration_sha256"),
        "The same-small-step bridge registration is not tied to the locked E06 experiment.",
    )
    return {
        comparison_path: comparison_sha, main_audit_path: core._digest(main_audit_path), registration_path: registration_sha,
        bridge_path: bridge_sha, BRIDGE_PROTOCOL_PATH: bridge_protocol_sha,
    }


def _scored_baseline(metadata, year):
    path = metadata["directory"] / f"private/scores_{year}_{BASE}.parquet"
    columns = list(dict.fromkeys([*core.MATCH_COLUMNS, *core.VALUE_COLUMNS]))
    return pd.read_parquet(path, columns=columns).sort_values(["months", "row_id"], ignore_index=True)


def _routes(metadata):
    with np.load(metadata["directory"] / "private/test_routes.npz", allow_pickle=False) as saved:
        rows, routes = saved["row_ids"], saved["routes"]
    count = metadata["evaluation_weeks"]
    leaves = len(metadata["gates"]["D_Strong"])
    core._require(rows.shape == (count,) and len(np.unique(rows)) == count and routes.shape == (count, 96)
                  and routes.dtype.kind in "iu" and routes.min() >= 0 and routes.max() < leaves,
                  f"Invalid fixed outer routes at {metadata['directory']}.")
    return rows, routes


def _compare_inputs(year, main, contextual):
    main_rows, main_routes = _routes(main)
    context_rows, context_routes = _routes(contextual)
    core._require(np.array_equal(main_rows, context_rows) and np.array_equal(main_routes, context_routes)
                  and np.array_equal(main["edges"], contextual["edges"]),
                  f"Evaluation routes, rows, or grid changed for {year}.")
    main_base, context_base = _scored_baseline(main, year), _scored_baseline(contextual, year)
    core._require(main_base.equals(context_base),
                  f"Scored baseline rows, labels, support or values changed for {year}.")
    row_lookup = pd.Index(context_rows.astype(str))
    row_ix = row_lookup.get_indexer(context_base["row_id"].astype(str))
    core._require((row_ix >= 0).all(), f"Some scored rows do not match a fixed route for {year}.")
    info = context_base[["months", "code"]].copy()
    info["code"] = info["code"].astype("string")
    for label, gate in {**contextual["gates"], **{MAIN_PREFIX + key: value for key, value in main["gates"].items()}}.items():
        info[label] = gate[context_routes].mean(axis=1)[row_ix]
    week_means = info.groupby(["months", "code"], sort=True)
    exposure = week_means[list(GATE_METHODS)].mean().assign(weeks=week_means.size())
    return context_rows, exposure


def _read_prediction(metadata, year, name, rows):
    path = metadata["directory"] / f"private/predictions_{year}_{name}.npz"
    with np.load(path, allow_pickle=False) as saved:
        states = saved["states"]
        core._require(np.array_equal(saved["row_ids"], rows) and np.array_equal(saved["edges"], metadata["edges"])
                      and states.shape == (len(rows), len(metadata["edges"]), 3) and states.dtype == np.float64
                      and np.isfinite(states).all(), f"Forecast archive is misaligned at {path}.")
    return states


def _identities(year, main, contextual, rows, pairs):
    names = dict.fromkeys(method for pair in pairs for method in pair)
    forecasts = {
        name: _read_prediction(main if name.startswith(MAIN_PREFIX) else contextual, year,
                               name.removeprefix(MAIN_PREFIX), rows)
        for name in names
    }
    records = []
    for method, reference in pairs:
        left, right = forecasts[method], forecasts[reference]
        delta = np.abs(left - right)
        bits = (left.view(np.uint64) != right.view(np.uint64)).any(axis=1)
        controls_matched = method in COMMON and reference == MAIN_PREFIX + method
        core._require(not bits[:, 1].any() and (not controls_matched or not bits.any()),
                      f"Delisting or a fixed control stopped being bitwise identical for {year}: {method}, {reference}.")
        for index, state in enumerate(core.STATES):
            values = delta if state == "joint" else delta[:, :, index]
            mismatches = bits.any(axis=1) if state == "joint" else bits[:, index]
            error = float(values.max())
            records.append(dict(
                scope=str(year), method=method, reference=reference, state=state,
                exact_equal=error == 0, bitwise_equal=not mismatches.any(), max_abs_error=error,
                probabilities=values.size, weeks=len(rows),
                unequal_weeks=int((values.reshape(len(rows), -1) != 0).any(axis=1).sum()),
                bitwise_unequal_weeks=int(mismatches.sum()),
            ))
    return records


def _discrimination(exposures, company):
    """Compare ranked gate values with the paired gain of the same fixed ungated action."""
    result = []
    for scope, years in core.SCOPES.items():
        for months in core.MONTHS:
            samples = []
            for year in years:
                exposure = exposures[year]
                if months not in exposure.index.get_level_values("months"):
                    continue
                frames = company[year]
                gain = (frames[BASE][core.IBS_COLUMNS] - frames[GLOBAL][core.IBS_COLUMNS]).xs(months, level="months")
                samples.append(exposure.xs(months, level="months").join(gain, how="inner", validate="1:1"))
                core._require(len(samples[-1]) == len(gain), f"Gate and gain companies differ at {year}/{months}.")
            if not samples:
                continue
            scored_weeks = pd.concat(samples)
            weeks = scored_weeks.pop("weeks")
            companies = weeks.groupby(level="code").sum()
            pooled = scored_weeks.mul(weeks, axis=0).groupby(level="code").sum().div(companies, axis=0)
            ranks = pooled.rank(method="average")
            for method in GATE_METHODS:
                gate = pooled[method]
                for state, column in zip(core.STATES, core.IBS_COLUMNS):
                    gain = pooled[column]
                    if len(companies) < 2:
                        reason = "insufficient_companies"
                    elif gate.nunique() < 2:
                        reason = "constant_gate"
                    elif gain.nunique() < 2:
                        reason = "constant_fixed_action_gain"
                    else:
                        reason = "estimated"
                    result.append(dict(
                        scope=scope, months=months, method=method, state=state,
                        spearman_rho=ranks[method].corr(ranks[column]) if reason == "estimated" else np.nan,
                        spearman_status=reason, mean_company_gate=gate.mean(), mean_company_global_gain=gain.mean(),
                        companies=len(companies), weeks=int(companies.sum()),
                        companies_with_positive_gate=int(gate.gt(0).sum()),
                    ))
    return pd.DataFrame(result)


def _bridge_intervals(company, choices, fixed):
    results = []
    ids = sorted(set().union(*(set(frames[BASE].index.get_level_values("code")) for frames in company.values())))
    poisson = pd.DataFrame([core.company_poisson_weights(code) for code in ids], index=ids)
    paired = pd.DataFrame(fixed)
    for method, reference, selected, control in BRIDGE_RESELECTION:
        alternatives = {year: {"E": family[selected], "D": family[control]} for year, family in choices.items()}
        rows = paired[paired["method"].eq(method) & paired["reference"].eq(reference)]
        for (scope, months), window in rows.groupby(["scope", "months"], sort=False):
            eligible = {}
            for year in core.SCOPES[scope]:
                frames = company[year]
                if months in frames[BASE].index.get_level_values("months"):
                    methods = set(alternatives[year]["E"]) | set(alternatives[year]["D"]) | {BASE}
                    eligible[year] = {name: frames[name].xs(months, level="months") for name in methods}
            weeks = core._pool_companies([frames[BASE] for frames in eligible.values()])["weeks"]
            reps = core._reselection_replicates(eligible, weeks, alternatives, poisson)
            lo, hi = np.quantile(reps, (0.025, 0.975), axis=0)
            for state, low, high, mean in zip(core.STATES, lo, hi, reps.mean(axis=0)):
                estimate = window.loc[window["state"].eq(state)].iloc[0]
                keys = ("scope", "months", "years_scored", "method", "reference", "state", "difference", "companies", "weeks")
                results.append(dict(
                    {key: estimate[key] for key in keys}, CI_low=low, CI_high=high, bootstrap_mean=mean,
                    bootstrap_reps=core.REPS, valid_replicates=len(reps), bootstrap="company_poisson_with_gate_reselection",
                ))
    return results


def _labeled(table):
    frame = pd.DataFrame(table).copy()
    for column, label in (("method", "experiment"), ("reference", "reference_experiment")):
        if column in frame:
            main = frame[column].str.startswith(MAIN_PREFIX)
            bridge = frame[column].str.startswith("Bridge_")
            frame[label] = np.select([main, bridge], ["main", "E06_bridge"], default="E06_context")
            frame[column] = frame[column].str.removeprefix(MAIN_PREFIX)
    return frame.assign(post_main_outcome_inspired=True, retrospective=True)


def _interval(row):
    return f"{row.difference:+.6g} [{row.CI_low:+.6g}, {row.CI_high:+.6g}]"


def _notes(paired, reselected, discrimination, maturity):
    context_main = [(method, MAIN_PREFIX + method) for method in STRONG]
    bridge_main = [(method, MAIN_PREFIX + reference) for method, reference in zip(BRIDGE, STRONG)]
    against_fixed = [(method, control) for method in STRONG for control in (GLOBAL, COUNT, BASE)]
    pairs = [core.PRIMARY, ("Bridge_E_Strong", "Bridge_D_Strong"), *zip(STRONG, BRIDGE),
             *bridge_main, *context_main, *against_fixed]
    aliases = {
        "D_Strong": "上下文 D", "E_Strong": "上下文 E", "Bridge_D_Strong": "桥 D", "Bridge_E_Strong": "桥 E",
        MAIN_PREFIX + "D_Strong": "主实验 D", MAIN_PREFIX + "E_Strong": "主实验 E",
        GLOBAL: "全局固定步", COUNT: "公司数折扣", BASE: "基线 B",
    }
    left_right = lambda pair: f"{aliases[pair[0]]} − {aliases[pair[1]]}"
    fixed = pd.DataFrame(paired).set_index(["scope", "months", "method", "reference", "state"])
    reselected = pd.DataFrame(reselected).set_index(["scope", "months", "method", "reference", "state"])
    mature = maturity[2025].loc[18]
    lines = [
        "# E06 叶内配对证据背景探索", "",
        "主实验结果已经查看。本轮由主实验中叶内正收益与森林不利贡献并存的现象启发。主实验结论继续以原锁定方案为准。",
        "", "两种探索方法在部署时都沿相同的冻结 B/T 执行 `h=.25` 的叶内动作。"
        "桥接证据在原叶背景上以 `h/96` 计算配对收益，再乘 96。上下文证据以同一小步和尺度在公司整组 OOB 子森林背景上计算。"
        "上下文减桥接对照保持证据的边际步长与曲率尺度相同。桥接减主实验反映把原叶证据改用更小边际步长的影响。"
        "两种证据都只评价单叶边际动作，部署时多叶同时更新仍含叶间平方交叉项。",
        "", "## 固定模型公司配对", "",
        "下表为三年合并。先在公司内平均可评分周，再对公司等权。差值为左式减右式的 IBS，负值表示左式误差较低。"
        "括号内为 1,000 次公司配对抽样的 95% 百分位描述区间。自然月样本按同口径成熟期纳入。",
        "", "| 对比 | 完整联合 IBS | 18 月联合 IBS | 完整恢复 IBS | 18 月恢复 IBS |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for method, reference in pairs:
        values = [_interval(fixed.loc[("all", months, method, reference, state)])
                  for state in ("joint", "R") for months in (0, 18)]
        lines.append(f"| {left_right((method, reference))} | " + " | ".join(values) + " |")

    lines.extend(["", f"2025 年 18 个月含 {int(mature.companies)} 家公司和 {int(mature.weeks)} 条成熟周。"
                  "2025 年 24 个月缺少成熟支持。三组固定对照 B、全局固定步和公司数折扣的曲线与逐周评分均与主实验逐点相同。"
                  "所有方法的退市预测逐位相同。", "",
                  "| 上下文 E − 上下文 D | 完整联合 IBS | 18 月联合 IBS |", "| --- | ---: | ---: |"])
    for scope in ("2023", "2024", "2025", "2024on"):
        values = [_interval(fixed.loc[(scope, months, *core.PRIMARY, "joint")]) for months in (0, 18)]
        lines.append(f"| {scope} | " + " | ".join(values) + " |")

    lines.extend(["", "## 门控重选区间", "",
                  "开发和评价中出现的同一家公司共享每次 Poisson 权重。点估计仍取原锁定配置。"
                  "区间计入探索方法门控重选，条件为原森林、目标和证据面板。跨主实验的比较采用上一节的固定模型区间。", "",
                  "| 对比 | 完整联合 IBS | 18 月联合 IBS |", "| --- | ---: | ---: |"])
    for pair in [core.PRIMARY, *(item[:2] for item in BRIDGE_RESELECTION)]:
        values = [_interval(reselected.loc[("all", months, *pair, "joint")]) for months in (0, 18)]
        lines.append(f"| {left_right(pair)} | " + " | ".join(values) + " |")

    ranks = discrimination.query("scope == 'all' and months == 0 and state == 'joint'")
    lines.extend(["", "## 公司层面收益辨别", "",
                  "以下为公司平均路由门控与同一全局固定动作的实际联合 IBS 收益之间的完整曲线 Spearman 秩相关。"
                  "这是对同一批已查看评价公司的描述，门控或收益为常数时没有可辨别的秩相关。", "",
                  "| 方法 | Spearman ρ | 公司 |", "| --- | ---: | ---: |"])
    for row in ranks.itertuples(index=False):
        label = MAIN_PREFIX + row.method if row.experiment == "main" else row.method
        rho = f"{row.spearman_rho:+.4f}" if np.isfinite(row.spearman_rho) else "留空"
        lines.append(f"| {aliases[label]} | {rho} | {row.companies} |")
    lines.extend(["", "[各年度、分项与全部期限配对](paired_comparisons.csv) · [门控重选区间](reselection_uncertainty.csv) · "
                  "[逐点预测一致性](prediction_identity.csv) · [分期限收益辨别](gate_gain_discrimination.csv)"])
    return "\n".join(lines) + "\n"


def run(main_run, context_root):
    """Write E06 aggregates only; never modify either run's saved scores or models."""
    main_root, context = Path(main_run).resolve(), Path(context_root).resolve()
    output = context / "compare"
    core._require(main_root != context and tuple(core.YEARS) == YEARS and PROTOCOL["experiment_id"] == "E06",
                  "E06 needs its own run and the registered deployment years.")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    main, main_lock_path, main_sha, _ = _load_locked(main_root, contextual=False)
    contextual, context_lock_path, context_sha, context_lock = _load_locked(context, contextual=True)
    frozen = _check_registration(main_root, context, main_sha, context_lock)
    frozen.update({main_lock_path: main_sha, context_lock_path: context_sha, PROTOCOL_PATH: core._digest(PROTOCOL_PATH)})
    reported = contextual[YEARS[0]]["reported"]
    pairs = tuple(dict.fromkeys((
        *((method, BASE) for method in reported if method != BASE),
        *WITHIN_CONTEXT, *BETWEEN_RUNS,
    )))
    company, maturity, exposures, identities = {}, {}, {}, []
    for year in YEARS:
        rows, exposures[year] = _compare_inputs(year, main[year], contextual[year])
        main_scores, main_maturity = core._company_scores(year, main[year])
        context_scores, maturity[year] = core._company_scores(year, contextual[year])
        core._require(maturity[year].equals(main_maturity)
                      and all(context_scores[method].equals(main_scores[method]) for method in COMMON),
                      f"Fixed controls or mature scores differ for {year}.")
        company[year] = {**context_scores, **{MAIN_PREFIX + method: scores for method, scores in main_scores.items()}}
        identities.extend(_identities(year, main[year], contextual[year], rows, pairs))

    names = (*reported, *(MAIN_PREFIX + method for method in MAIN_METHODS))
    choices = {y: contextual[y]["choices"] for y in YEARS}
    scores, paired, reselection = core._summaries(company, names, choices, pairs)
    reselection.extend(_bridge_intervals(company, choices, paired))
    tables = {
        "scores": _labeled(scores), "paired_comparisons": _labeled(paired),
        "reselection_uncertainty": _labeled(reselection), "prediction_identity": _labeled(core._scope_identities(identities)),
        "gate_gain_discrimination": _labeled(_discrimination(exposures, company)),
    }
    development = core._development_cv(context)
    if development is not None:
        tables["development_cv_summary"] = _labeled(development)
    audit = dict(
        status="passed", experiment_id="E06", selection_lock_sha256=context_sha,
        main_model_lock_sha256=main_sha, protocol_sha256=core._digest(PROTOCOL_PATH),
        main_comparison_sha256=frozen[main_root / "compare/paired_comparisons.csv"],
        bridge_protocol_sha256=frozen[BRIDGE_PROTOCOL_PATH],
        bridge_registration_sha256=frozen[context / "audit/bridge_registration.json"],
        post_main_outcome_inspired=True, retrospective=True, no_outer_selection=True,
        matched_fixed_routes_grid_rows_and_scored_windows=True, matched_controls_prediction_bitwise=list(COMMON),
        protected_D_prediction_bitwise=True, company_equal_after_week_mean=True,
        evaluation_weeks=sum(year["evaluation_weeks"] for year in contextual.values()),
        bootstrap_reps=core.REPS, bootstrap_seed=core.SEED,
        fixed_bootstrap="paired company resampling after matching weekly outer rows",
        reselection_bootstrap="within E06 and the bridge, with locked gate reselection and fixed B/T, forests and panels",
        discrimination="company mean routed gate vs paired observed IBS gain of the same fixed global action; descriptive Spearman",
        maturity=[dict(year=y, months=int(months), companies=int(row["companies"]), weeks=int(row["weeks"]))
                  for y, table in maturity.items() for months, row in table.iterrows()],
    )
    with TemporaryDirectory(prefix=".e06-compare-", dir=context) as temporary:
        stage = Path(temporary) / "compare"
        stage.mkdir()
        for name, frame in tables.items():
            frame.to_csv(stage / f"{name}.csv", index=False)
        (stage / "execution_notes_zh.md").write_text(_notes(paired, reselection, tables["gate_gain_discrimination"], maturity),
                                                     encoding="utf-8")
        (stage / "comparison_check.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n",
                                                     encoding="utf-8")
        core._require(all(core._digest(path) == sha for path, sha in frozen.items()),
                      "A registration or comparison lock changed during the E06 aggregation.")
        output.mkdir(exist_ok=False)
        stage.rename(output)
    print(f"E06 COMPARE PASSED {len(scores)} scores, {len(paired)} fixed pairs, {len(reselection)} reselection rows",
          flush=True)
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--main-run", type=Path, required=True)
    parser.add_argument("--context-run", type=Path, required=True)
    args = parser.parse_args()
    run(args.main_run, args.context_run)
