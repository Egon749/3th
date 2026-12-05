"""Post-score support analysis of immutable FD-RSF action models."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


YEARS = (2023, 2024, 2025)
WINDOWS = (0, 18)
STATES = ("S", "D", "R", "joint")
IBS = [f"IBS_{state}" for state in STATES]
BASE = "B_Base"
LINEAR = ("D_Strong", "E_Strong")
RECENT = ("Recent_D_Strong", "Recent_E_Strong")
SUPPORT_BINS = ("zero", "(0,.1]", "(.1,.25]", "(.25,.5]", "(.5,.75]", "(.75,1]")
TOL = 1e-10
OUTPUTS = (
    "support_fixed_gain_summary.csv",
    "support_fixed_gain_by_company_bin.csv",
    "support_raw_panel_distribution.csv",
    "support_2025_matched_windows.csv",
    "support_analysis_checks.csv",
    "support_notes_zh.md",
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _read_json(path):
    return json.loads(path.read_text())


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _max_error(left, right):
    return float(np.abs(np.asarray(left) - np.asarray(right)).max(initial=0))


def _verify(root):
    lock_path = root / "audit/selection_locked.json"
    lock = _read_json(lock_path)
    lock_hash = _digest(lock_path)
    comparison = _read_json(root / "compare/comparison_check.json")
    _require(
        set(lock["years"]) == set(map(str, YEARS)) and lock["status"] == "locked"
        and comparison["status"] == "passed" and comparison["evaluation_weeks"] == 8812
        and comparison["selection_lock_sha256"] == lock_hash,
        "All evaluations and comparisons must pass with the same all-year lock.",
    )
    for year in YEARS:
        annual = root / f"year_{year}"
        model_hash = _digest(annual / "private/model.npz")
        _require(model_hash == lock["years"][str(year)]["model_sha256"], "Locked model changed.")
        for name in ("full_entrypoint", "support_diagnostics", "rule_states"):
            audit = _read_json(annual / f"audit/{name}.json")
            _require(
                audit["status"] == "passed" and audit["selection_lock_sha256"] == lock_hash,
                f"{name} is incomplete or belongs to another lock for {year}.",
            )
    return lock_hash


def _score_file(private, year, method):
    score = pd.read_parquet(
        private / f"scores_{year}_{method}.parquet",
        columns=["row_id", "code", "months", "h_days", *IBS],
    )
    score["row_id"] = score.row_id.astype(str)
    _require(not score.duplicated(["months", "row_id"]).any(), f"Repeated score row: {method}")
    return score.set_index(["months", "row_id"]).sort_index()


def _route_index(private, base):
    with np.load(private / "test_routes.npz", allow_pickle=False) as z:
        routes, ids = z["routes"], z["row_ids"].astype(str)
    mapping = pd.Index(ids)
    _require(
        routes.shape == (len(ids), 96) and mapping.is_unique
        and set(base.loc[0].index) == set(ids), "Evaluation route and full-score rows differ.",
    )
    return routes, mapping


def _ranks(x, y):
    x, y = np.asarray(x), np.asarray(y)
    if not (np.isfinite(x).all() and np.isfinite(y).all() and len(x)):
        return np.nan, np.nan
    rx = pd.Series(x).rank().to_numpy()
    ry = pd.Series(y).rank().to_numpy()
    rho = float(np.corrcoef(rx, ry)[0, 1]) if np.ptp(rx) and np.ptp(ry) else np.nan
    pos = y > 0
    p, n = int(pos.sum()), int((~pos).sum())
    auc = (rx[pos].sum() - p * (p + 1) / 2) / (p * n) if p and n else np.nan
    return rho, auc


def _panel_distribution(meta, data, routes, codes):
    n = data[["n0", "n1"]].to_numpy(int)
    present = data[["n_present0", "n_present1"]].to_numpy(int)
    scorable = data[["n_scorable0", "n_scorable1"]].to_numpy(int)
    _require(
        ((0 <= n) & (n <= scorable) & (scorable <= present)).all(), "Raw support counts disagree."
    )
    _, code_idx, weeks = np.unique(codes, return_inverse=True, return_counts=True)
    week_weight = 1 / (len(weeks) * weeks[code_idx] * routes.shape[1])
    paths = np.bincount(routes.ravel(), minlength=len(data))
    weighted = np.bincount(
        routes.ravel(), weights=np.repeat(week_weight, routes.shape[1]), minlength=len(data),
    )
    _require(abs(weighted.sum() - 1) < TOL, "Company-equal route weights do not sum to one.")
    counts = {
        "raw_present_panels": (present > 0).sum(axis=1),
        "raw_scorable_panels": (scorable > 0).sum(axis=1),
        "raw_action_panels": (n > 0).sum(axis=1),
        "rule_active_panels": data[["active0", "active1"]].sum(axis=1).to_numpy(int),
        "rule_informative_panels": data[["informative0", "informative1"]].sum(axis=1).to_numpy(int),
        "raw_action_companies": n.sum(axis=1),
        "raw_singleton_panels": (n == 1).sum(axis=1),
        "exact_candidate_same": data.candidate_same.to_numpy(int),
        "rule_disabled": data.rule_disabled.to_numpy(int),
    }
    result = []
    for dimension, values in counts.items():
        categories = range(3) if dimension.endswith("_panels") else range(int(values.max()) + 1)
        for value in categories:
            group = values == value
            result.append(
                dict(
                    **meta, dimension=dimension, value=value, leaves=int(group.sum()),
                    paths=int(paths[group].sum()), company_equal_path_share=float(weighted[group].sum()),
                    overall_leaves=len(n), overall_paths=routes.size, companies=len(weeks), weeks=len(codes),
                )
            )
    return result


def _window_analysis(root, year):
    annual = root / f"year_{year}"
    private = annual / "private"
    base = _score_file(private, year, BASE)
    routes, mapping = _route_index(private, base)
    detail = pd.read_parquet(
        private / "support_company_detail.parquet",
        columns=[
            "code", "weeks", "method", "months", "gate", "gain_vs_B_joint",
            "gain_U_fixed025_joint", "gain_leaf_local_025_joint",
        ],
    )
    rank_archive = pd.read_csv(annual / "results/support_gain_discrimination.csv")
    diagonals = pd.read_parquet(private / "gate_diagnostics.parquet")
    recent_scores = {
        method: _score_file(private, year, method)
        for method in ("Recent_Global_h025", *RECENT)
    }
    gains, bins, panels = [], [], []
    for months in WINDOWS:
        ref = base.loc[months]
        ix = mapping.get_indexer(ref.index)
        _require((ix >= 0).all(), "Scored week not in the frozen route table.")
        route = routes[ix]
        for method in (*LINEAR, *RECENT):
            direction = "recent" if method in RECENT else "linear"
            meta = dict(year=year, months=months, direction=direction, method=method)
            diag = diagonals[diagonals.method.eq(method)].sort_values("leaf")
            _require(
                np.array_equal(diag.leaf, np.arange(len(diag))) and route.max() < len(diag),
                f"Leaf rows not aligned for {method}.",
            )
            panels.extend(_panel_distribution(meta, diag, route, ref.code.to_numpy()))
            exposure = pd.DataFrame(dict(code=ref.code, gate=diag.gate.to_numpy()[route].mean(axis=1)))
            if direction == "linear":
                company = detail[detail.method.eq(method) & detail.months.eq(months)].set_index("code")
                reg = exposure.groupby("code").gate.mean().reindex(company.index)
                _require(_max_error(company.gate, reg) < TOL, f"Support archive gate differs: {method}.")
                local = company.gain_leaf_local_025_joint.to_numpy()
                archival = rank_archive[
                    rank_archive.method.eq(method) & rank_archive.months.eq(months)
                    & rank_archive.level.eq("within_company_leaf")
                ].iloc[0]
            else:
                for name, score in recent_scores.items():
                    _require(
                        score.loc[months][["code", "h_days"]].equals(ref[["code", "h_days"]]),
                        f"Recent score rows, companies or horizons differ for {name}.",
                    )
                exposure["gain_vs_B_joint"] = ref.IBS_joint - recent_scores[method].loc[months].IBS_joint
                exposure["gain_U_fixed025_joint"] = (
                    ref.IBS_joint - recent_scores["Recent_Global_h025"].loc[months].IBS_joint
                )
                cohort = exposure.groupby("code", sort=True)
                company = cohort.mean().assign(weeks=cohort.size())
                local = np.full(len(company), np.nan)
                archival = {}
            fixed = company.gain_U_fixed025_joint.to_numpy()
            chosen = company.gain_vs_B_joint.to_numpy()
            gate = company.gate.to_numpy()
            local_valid = np.isfinite(local)
            fixed_rho, fixed_auc = _ranks(gate, fixed)
            chosen_rho, chosen_auc = _ranks(gate, chosen)
            if direction == "linear":
                registered = rank_archive[
                    rank_archive.method.eq(method) & rank_archive.months.eq(months)
                    & rank_archive.level.eq("company") & rank_archive.gain_metric.eq("gain_U_fixed025")
                ].iloc[0]
                _require(
                    np.allclose(
                        [fixed_rho, fixed_auc], [registered.spearman, registered.auc_positive_gain],
                        atol=TOL, rtol=0, equal_nan=True,
                    ),
                    f"Archived support discrimination differs for {method}.",
                )
            gains.append(
                dict(
                    **meta, companies=len(company), weeks=int(company.weeks.sum()),
                    mean_gate=float(gate.mean()), fixed_forest_gain=float(fixed.mean()),
                    fixed_leaf_local_gain=float(local[local_valid].mean()) if local_valid.any() else np.nan,
                    selected_forest_gain=float(chosen.mean()), gate_vs_fixed_forest_spearman=fixed_rho,
                    gate_vs_fixed_forest_auc=fixed_auc, gate_vs_selected_forest_spearman=chosen_rho,
                    gate_vs_selected_forest_auc=chosen_auc,
                    fixed_positive_companies=int((fixed > 0).sum()), fixed_negative_companies=int((fixed < 0).sum()),
                    fixed_zero_companies=int((fixed == 0).sum()),
                    local_vs_fixed_forest_spearman=_ranks(local, fixed)[0],
                    local_forest_sign_mismatch_companies=(
                        int((np.sign(local) != np.sign(fixed)).sum()) if local_valid.all() else np.nan
                    ),
                    within_company_leaf_spearman=archival.get("spearman", np.nan),
                    within_company_leaf_auc=archival.get("auc_positive_gain", np.nan),
                    within_company_leaf_spearman_companies=archival.get("valid_spearman_companies", np.nan),
                    within_company_leaf_auc_companies=archival.get("valid_auc_companies", np.nan),
                )
            )
            group = np.searchsorted([0, .1, .25, .5, .75, 1], gate, side="left")
            for i, label in enumerate(SUPPORT_BINS):
                keep = group == i
                bins.append(
                    dict(
                        **meta, support_bin=label, companies=int(keep.sum()),
                        weeks=int(company.weeks.to_numpy()[keep].sum()),
                        mean_gate=float(gate[keep].mean()) if keep.any() else np.nan,
                        fixed_forest_gain=float(fixed[keep].mean()) if keep.any() else np.nan,
                        fixed_leaf_local_gain=(
                            float(local[keep & local_valid].mean()) if (keep & local_valid).any() else np.nan
                        ),
                        selected_forest_gain=float(chosen[keep].mean()) if keep.any() else np.nan,
                    )
                )
    return gains, bins, panels


def _frozen_outcomes(root, year):
    record = _read_json(root / "private/preservation_before.json")
    relative = f"private/input_v1/baseline/data/{year}_test_rows.parquet"
    path = Path(record["roots"]["FROZEN_RUN"]) / relative
    expected = next(row for row in record["records"] if row["root"] == "FROZEN_RUN" and row["path"] == relative)
    checksum = _digest(path)
    _require(checksum == expected["sha256"] and path.stat().st_size == expected["bytes"],
             "Frozen outcome source changed.")
    result = pd.read_parquet(path, columns=["row_id", "annual_time", "annual_event"])
    result["row_id"] = result.row_id.astype(str)
    _require(result.row_id.is_unique, "Repeated frozen outcome row.")
    return result.set_index("row_id"), checksum


def _forest(curves, routes):
    prediction = np.zeros((len(routes), *curves.shape[1:]))
    for tree in range(routes.shape[1]):
        prediction += curves[routes[:, tree]] / routes.shape[1]
    return prediction


def _weights(edges, horizon, time, event):
    starts = np.r_[0., edges]
    stops = np.r_[edges, edges[-1]]
    width = np.maximum(np.minimum(horizon[:, None], stops) - starts, 0)
    event_or_horizon = np.where(event > 0, np.minimum(time, horizon), horizon)
    before = np.clip(event_or_horizon[:, None] - starts, 0, width)
    after = width - before
    truth_width = np.stack((before, after * (event == 1)[:, None], after * (event == 2)[:, None]), axis=-1)
    return width / horizon[:, None], truth_width / horizon[:, None, None]


def _with_joint(values):
    return np.column_stack([values, values.sum(axis=1)])


def _moment(width, q, u):
    return np.einsum("wh,whs,whs->ws", width, q, u)


def _loss_terms(base, pred, width, truth):
    # All entries are already equal-tree averages. The common initial state is
    # included for total-loss regression although it cancels in the contrast.
    delta = pred - base
    square = _with_joint(_moment(width, delta, delta))
    cross = _with_joint(2 * (_moment(width, base, delta) - np.einsum("whs,whs->ws", truth, delta)))
    loss = _with_joint(
        _moment(width, pred, pred) + np.sum(truth * (1 - 2 * pred), axis=1),
    )
    return loss, square, cross


def _decomposition(root):
    year = 2025
    annual = root / f"year_{year}"
    private = annual / "private"
    base = _score_file(private, year, BASE)
    routes, mapping = _route_index(private, base)
    outcomes, outcome_hash = _frozen_outcomes(root, year)
    full, mature = base.loc[0], base.loc[18]
    _require((len(full), full.code.nunique(), len(mature), mature.code.nunique()) == (3410, 53, 201, 52),
             "Unexpected 2025 full and 18-month denominators.")
    references = {
        "full_all_weeks": (0, full),
        "full_same_18m_weeks": (0, full.loc[mature.index]),
        "mature_18m_same_weeks": (18, mature),
    }
    methods = (BASE, "B_Global_h025", *LINEAR, "Strict_at_EStrong", "F_HistoricalER", "F_HistoricalLinear")
    with np.load(private / "model.npz", allow_pickle=False) as z:
        edges = z["edges"]
        method_indices = {name: i for i, name in enumerate(z["methods"])}
        curves = z["curves"][[method_indices[method] for method in methods]]
    starts = np.broadcast_to([1., 0., 0.], (len(routes), 1, 3))
    predictions = {}
    route_error = 0.
    for name, leaves in zip(methods, curves, strict=True):
        prediction = _forest(leaves, routes)
        with np.load(private / f"predictions_{year}_{name}.npz", allow_pickle=False) as z:
            _require(np.array_equal(z["row_ids"].astype(str), mapping) and np.array_equal(z["edges"], edges),
                     f"Prediction archive alignment differs for {name}.")
            route_error = max(route_error, _max_error(prediction, z["states"]))
        predictions[name] = np.concatenate([starts, prediction], axis=1)
    _require(route_error < TOL, "Equal-tree forest reconstruction differs from prediction archive.")
    original = pd.read_csv(annual / "results/loss_decomposition.csv")
    record, score_error, identity_error, archived_error = [], 0., 0., 0.
    scores = {method: _score_file(private, year, method) for method in methods}
    for label, (months, reference) in references.items():
        ids = reference.index
        index = mapping.get_indexer(ids)
        _require((index >= 0).all(), "Matched weekly rows differ from the frozen route table.")
        outcome = outcomes.loc[ids]
        horizon = reference.h_days.to_numpy()
        time = outcome.annual_time.to_numpy()
        event = outcome.annual_event.to_numpy()
        _require(
            np.isfinite(time).all() and (time >= 0).all() and np.isin(event, [0, 1, 2]).all()
            and not np.any((event == 0) & (time < horizon - 1e-8)),
            "Unsupported observed times in matched scoring.",
        )
        width, truth = _weights(edges, horizon, time, event)
        P0 = predictions[BASE][index]
        base_ibs = reference[IBS].to_numpy()
        actual = {}
        codes = reference.code.to_numpy()
        for method in methods:
            archive = scores[method].loc[months].loc[ids]
            _require(archive[["code", "h_days"]].equals(reference[["code", "h_days"]]),
                     f"Archived weekly comparison differs for {method}.")
            loss, square, cross = _loss_terms(P0, predictions[method][index], width, truth)
            score_error = max(score_error, _max_error(archive[IBS], loss))
            identity_error = max(identity_error, _max_error(loss - base_ibs, square + cross))
            actual[method] = (loss - base_ibs, square, cross)
        for method, reference_method in [(m, BASE) for m in methods[1:]] + [
            ("E_Strong", "D_Strong"), ("E_Strong", "Strict_at_EStrong"),
        ]:
            values = [
                pd.DataFrame(left - right).groupby(codes).mean().mean().to_numpy()
                for left, right in zip(actual[method], actual[reference_method], strict=True)
            ]
            for j, state in enumerate(STATES):
                difference, square, cross = (value[j] for value in values)
                match = original[
                    original.method.eq(method) & original.months.eq(months) & original.state.eq(state)
                ]
                if label != "full_same_18m_weeks" and reference_method == BASE and len(match):
                    archived_error = max(
                        archived_error,
                        _max_error([difference, square, cross],
                                   [match.difference.item(), match.A.item(), 2 * match.C.item()]),
                    )
                record.append(dict(
                    year=year, slice=label, months=months, method=method, reference=reference_method,
                    state=state, companies=len(np.unique(codes)), weeks=len(ids),
                    week_equal_mean_h_days=float(horizon.mean()), delta_IBS=difference,
                    square_relative_to_B=square, twice_cross_relative_to_B=cross,
                ))
    _require(max(score_error, identity_error, archived_error) < TOL,
             "Independent forest-first scores or error decomposition differ from evaluation.")
    checks = dict(
        year=year, outcomes_sha256=outcome_hash, forest_prediction_max_error=route_error,
        weekly_IBS_max_error=score_error, square_cross_identity_max_error=identity_error,
        published_decomposition_max_error=archived_error, postscore_descriptive=True,
    )
    return record, checks


def _write_notes(path, gain, bins, panels, decomposition, checks, root, lock_hash):
    def num(x, digits=6):
        return f"{x:+.{digits}f}" if np.isfinite(x) else "不可算"

    def table(headers, data):
        return "\n".join([
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join("---" for _ in headers) + " |",
            *("| " + " | ".join(map(str, row)) + " |" for row in data),
        ])

    def pick(frame, **values):
        for key, value in values.items():
            frame = frame[frame[key].eq(value)]
        _require(len(frame) == 1, f"Expected one summary row for {values}.")
        return frame.iloc[0]

    def exposure(year, direction, dimension, categories):
        method = "E_Strong" if direction == "linear" else "Recent_E_Strong"
        f = panels[
            panels.year.eq(year) & panels.method.eq(method) & panels.months.eq(0)
            & panels.dimension.eq(dimension) & panels.value.isin(categories)
        ]
        return f.company_equal_path_share.sum()

    comparisons = pd.read_csv(root / "compare/paired_comparisons.csv", dtype={"scope": str})
    original_recent = [
        pick(comparisons, scope="2024", months=m, method="Recent_E_Strong", reference="Recent_D_Strong", state="joint")
        for m in WINDOWS
    ]
    rank_rows = [
        (
            row.year, row.months, row.method, row.companies, num(row.gate_vs_fixed_forest_spearman, 3),
            num(row.gate_vs_fixed_forest_auc, 3), num(row.within_company_leaf_spearman, 3),
            num(row.fixed_forest_gain), num(row.fixed_leaf_local_gain), num(row.selected_forest_gain),
        )
        for row in gain.itertuples(index=False) if row.direction == "linear" or row.year == 2024
    ]
    observed_bins = [
        (
            row.year, row.months, row.method, row.support_bin, row.companies,
            num(row.fixed_forest_gain), num(row.selected_forest_gain),
        )
        for row in bins.itertuples(index=False)
        if row.direction == "linear" and row.year in (2023, 2025) and row.companies > 0
    ]
    panel_rows = [
        (
            y, d, *[f"{exposure(y,d,'raw_action_panels',[i]):.1%}" for i in range(3)],
            f"{exposure(y,d,'raw_action_companies',range(1,5)):.1%}",
            f"{exposure(y,d,'raw_singleton_panels',(1,2)):.1%}",
            f"{exposure(y,d,'rule_informative_panels',(2,)):.1%}",
        )
        for y, d in [(2023, "linear"), (2024, "linear"), (2024, "recent"), (2025, "linear")]
    ]
    slices = ["full_all_weeks", "full_same_18m_weeks", "mature_18m_same_weeks"]
    methods = ["B_Global_h025", "E_Strong", "D_Strong", "F_HistoricalER", "F_HistoricalLinear"]
    sliced = [
        (
            method,
            *[num(pick(decomposition, slice=label, method=method, reference=BASE, state="joint").delta_IBS)
              for label in slices],
        )
        for method in methods
    ]
    relative = [
        num(pick(decomposition, slice=label, method="E_Strong", reference="D_Strong", state="joint").delta_IBS)
        for label in slices
    ]
    pieces = [
        (
            f"{method} / {months}", state, num(row.square_relative_to_B),
            num(row.twice_cross_relative_to_B), num(row.delta_IBS),
        )
        for method in ("B_Global_h025", "E_Strong", "D_Strong", "F_HistoricalER")
        for months, label in zip(("全随访", "18月"), (slices[0], slices[2]), strict=True)
        for state in ("S", "R")
        for row in [pick(decomposition, slice=label, method=method, reference=BASE, state=state)]
    ]
    text = [
        "# 门控支持、固定动作收益与森林误差",
        "",
        "本节在三年模型锁定、外层评分与原支持诊断完成后追加，目的为描述此前登记的机制问题。"
        "公司周复用原路由、成熟度、结局和预测。所有评分先在周内按可评分时间宽度归一，再在公司内平均周、公司间等权。"
        "叶和路径只用于构造暴露与局部统计。没有用追加分析重选方法或步长。",
        "",
        "## 支持能否区分同一固定动作的收益",
        "",
        "固定收益统一采用 \\(L(B)-L(U_{.25})\\)，其中每叶执行同一固定步长。"
        "公司门控为部署前锁定的叶门控，先按等权树、再按公司内适用周平均。"
        "局部列先在每家公司内比较有动作支持的叶，再对可计算的公司等权。正收益表示 IBS 降低。",
        "",
        table(
            ["年", "月", "门控", "公司", "公司ρ", "正收益AUC", "公司内局部ρ", "全局固定收益", "固定叶内收益", "实际门控收益"],
            rank_rows,
        ),
        "",
        "2023 完整曲线的公司秩呈正向，普通强组的固定动作正收益 AUC 高于 ER 强组。"
        "2025 完整曲线两种强组的公司秩均接近零且略为负，叶内秩仍弱正。"
        "这为跨年度稳定区分能力提供了反证。2025 年 18 月固定动作正收益为 47 家，负收益为 5 家，"
        "实际入选门控正收益为 51 家、负收益为 1 家。有限负例使 AUC 只宜描述。",
        "",
        table(["年", "月", "门控", "公司支持档", "公司", "固定动作收益", "实际门控收益"], observed_bins),
        "",
        "2025 的 ER 强组在完整曲线和 18 月两种口径下，较高的非空公司支持档均未对应较高的固定动作收益。"
        "同期普通强组的 18 月两档呈正向，完整曲线相反。较低支持档公司较少。"
        "固定叶内收益和固定森林收益的年度均值方向一致，但大小与公司内局部秩不同。"
        "森林 Brier 在平均概率之后计算，平方项包含跨路径乘积，局部收益不能直接相加为森林收益。",
        "",
        "## 面板与薄支持",
        "",
        table(["年", "方向", "原始可评价0面板", "1面板", "2面板", "总1–4家OOB", "含单公司面板", "启用且2个有方向面板"], panel_rows),
        "",
        "路径比例使用全曲线评分样本，先等树、公司内平均周，再公司等权。面板 OOB 公司在每叶按公司去重，"
        "两面板公司互斥。薄支持列按原始动作可评价公司数，完整人数分布及启用状态见 CSV。"
        "这里的原始可评价面板与规则启用、死区中性和非中性面板分别记录。"
        "同参数 ER 与严格普通在至多一个启用面板时 gate 精确相同，两面板使用的是同一冻结森林与方向，"
        "这不足以证明两份证据独立。",
        "",
        "2024 年主方向 830 片叶全部已到旧普通动作的终点，仍有 2,289 次可评分的 OOB 公司叶出现，"
        "可评价动作数为零。Recent 的 649 片叶存在不同的合法目标，1,791 次公司叶出现具备动作支持。"
        "Recent 全局固定动作完整曲线联合 IBS 相对 B 上升 0.000954，18 月下降 0.000932。"
        f"Recent 两强组的 E−D 完整曲线差 {num(original_recent[0].difference)}"
        f"（区间 {num(original_recent[0].CI_low)} 到 {num(original_recent[0].CI_high)}），"
        f"18 月差 {num(original_recent[1].difference)}"
        f"（区间 {num(original_recent[1].CI_low)} 到 {num(original_recent[1].CI_high)}）。"
        "替换固定方向产生可执行机会，当前样本未分辨出稳定的算子优势。",
        "",
        "## 2025 年完整曲线和成熟 18 月",
        "",
        "完整曲线有 53 家、3,410 周。成熟 18 月有 52 家、201 周。"
        "中间一列保留这 201 周和原完整随访时长，最后一列只将同一批周截到 18 自然月。"
        "两列周等权平均积分期限约为 565.13 与 548.78 天。",
        "",
        table(["模型相对B", "全部完整曲线", "同201周完整曲线", "同201周18月"], [*sliced, ("E_Strong−D_Strong", *relative)]),
        "",
        "主要反转在换到成熟周时已经出现。相同 201 周上将积分缩短到 18 月改变幅度较小。"
        "这项切片保留原方法和观测结果，表明样本构成与观察时长都随评分窗口改变，"
        "并未检验一个可推广的时间效应。18 月 ER 对严格普通的正向差与全局固定动作的收益同时存在。"
        "两强组相对 B 的联合收益约为 0.0110 和 0.0105，均小于同一方向的固定全局动作 0.0310。",
        "",
        "以下差值为方法减 B，负值表示误差下降。平方项是平均预测变化的非负能量，交叉项为 \\(2(P_B-Y)\\cdot\\Delta P\\)。",
        "",
        table(["模型和样本", "分项", "平方", "两倍交叉", "IBS差"], pieces),
        "",
        "完整样本中全局动作的 S 交叉项为正，R 交叉项虽为负却不足以抵消平方项。"
        "两强组完整曲线也呈 S 交叉项不利、R 交叉项弱有利而无法抵消平方项的格局。"
        "18 月成熟周的 S、R 交叉项均为较强负值，平方项没有变成收益来源。"
        "E−D 若列平方与交叉分量，表示两个模型各自相对 B 的分量之差。",
        "",
        "## 回归与边界",
        "",
        f"从锁定叶曲线按 96 棵树等权重建森林，再独立积分 2025 周得分。"
        f"预测重构最大误差为 {checks['forest_prediction_max_error']:.3g}，"
        f"逐周 IBS 最大误差为 {checks['weekly_IBS_max_error']:.3g}，"
        f"平方与交叉相加最大误差为 {checks['square_cross_identity_max_error']:.3g}。"
        "2025 年缺少成熟 24 月评分。这里的区间沿用固定模型公司配对重抽样，"
        "局部秩、细分层和追加切片均为回顾性诊断。",
        "",
        f"全年度模型锁 SHA-256 为 `{lock_hash}`。运行 `python -B research/er_action/support_analysis.py --run <已有完整运行目录>`。"
        "公司明细仍在原私有产物，新增 CSV 只包含汇总。",
    ]
    path.write_text("\n".join(text) + "\n", encoding="utf-8")


def run(root):
    """Read an audited, completed run and publish new aggregate-only diagnostics."""
    root = Path(root).resolve()
    out = root / "analysis"
    _require(not any((out / name).exists() for name in OUTPUTS), "Support analysis outputs already exist.")
    lock_hash = _verify(root)
    gain, bins, panels = [], [], []
    for year in YEARS:
        g, b, p = _window_analysis(root, year)
        gain.extend(g)
        bins.extend(b)
        panels.extend(p)
    decomposition, checks = _decomposition(root)
    gain, bins, panels, decomposition = map(pd.DataFrame, (gain, bins, panels, decomposition))
    _require(_verify(root) == lock_hash, "Evaluation lock changed during the analysis.")
    with TemporaryDirectory(prefix=".support_analysis_", dir=root) as directory:
        stage = Path(directory) / "analysis"
        stage.mkdir()
        gain.to_csv(stage / "support_fixed_gain_summary.csv", index=False)
        bins.to_csv(stage / "support_fixed_gain_by_company_bin.csv", index=False)
        panels.to_csv(stage / "support_raw_panel_distribution.csv", index=False)
        decomposition.to_csv(stage / "support_2025_matched_windows.csv", index=False)
        pd.DataFrame([dict(**checks, selection_lock_sha256=lock_hash)]).to_csv(
            stage / "support_analysis_checks.csv", index=False,
        )
        _write_notes(stage / "support_notes_zh.md", gain, bins, panels, decomposition, checks, root, lock_hash)
        out.mkdir(exist_ok=True)
        published = []
        try:
            for name in OUTPUTS:
                destination = out / name
                os.link(stage / name, destination)
                published.append(destination)
        except OSError:
            for destination in published:
                destination.unlink()
            raise
    print(f"SUPPORT_ANALYSIS_COMPLETE {out}", flush=True)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    run(parser.parse_args().run)
