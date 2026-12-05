"""Compare frozen gate development scores with complete-curve outer results."""

from argparse import ArgumentParser
import csv
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory


YEARS = ("2023", "2024", "2025")
STATES = ("S", "D", "R", "joint")
SCOPE_YEARS = {year: (year,) for year in YEARS} | {"all": YEARS, "2024on": YEARS[1:]}
# Fold counts are the registered company-hash split counts verified by the
# separate adapter audit. Analysis uses the per-company means supplied by CV.
FOLD_SIZES = {"2023": (4, 5, 6, 4, 9), "2024": (5, 5, 9, 4, 6), "2025": (5, 7, 7, 1, 4)}
REGISTERED_CANDIDATES = 2313
UNIQUE_PREDICTIONS = (1755, 330, 1766)
BOOTSTRAP_ONLY_METHODS = (20, 0, 74)

COMPARISONS = {
    "E01": [
        ("E_Strong", "D_Strong"), ("E_ER", "D_Pooled"), ("E_ER", "Strict_at_E"),
        ("ER_at_Strict", "D_Strict"), ("E_Strong", "Strict_at_EStrong"),
        ("Canonical_ER", "Canonical_Strict"), ("E_Cautious", "E_ER"), ("D_Strict", "D_Pooled"),
        ("D_Strong", "B_Base"), ("E_Strong", "B_Base"), ("D_Strong", "B_Global_h025"),
        ("E_Strong", "B_Global_h025"), ("D_Strong", "C_Count_h025"), ("E_Strong", "C_Count_h025"),
    ],
    "E02": [
        ("OldObj_DStrong", "D_Strong"), ("OldObj_EStrong", "E_Strong"),
        ("OldObj_EStrong", "OldObj_DStrong"), ("Canonical_Old_ER", "Canonical_ER"),
        ("Canonical_Old_Strict", "Canonical_Strict"), ("Canonical_Old_ER", "Canonical_Old_Strict"),
    ],
    "E03": [("Step_DStrong", "D_Strong"), ("Step_EStrong", "E_Strong"), ("Step_EStrong", "Step_DStrong")],
    "E04": [
        ("Binary_DStrong", "D_Strong"), ("Binary_EStrong", "E_Strong"),
        ("Binary_EStrong", "Binary_DStrong"),
    ],
    "E05": [
        ("Recent_E_Strong", "Recent_D_Strong"), ("Recent_D_Strong", "D_Strong"),
        ("Recent_E_Strong", "E_Strong"), ("Recent_D_Strong", "B_Base"),
        ("Recent_E_Strong", "B_Base"), ("Recent_D_Strong", "Recent_Global_h025"),
        ("Recent_D_Strong", "Recent_Count_h025"), ("Recent_E_Strong", "Recent_Global_h025"),
        ("Recent_E_Strong", "Recent_Count_h025"), ("Recent_Global_h025", "B_Global_h025"),
        ("Recent_Count_h025", "C_Count_h025"), ("Recent_Canonical_ER", "Recent_Canonical_Strict"),
        ("Recent_Canonical_ER", "Canonical_ER"), ("Recent_Canonical_Strict", "Canonical_Strict"),
    ],
}

SPOTLIGHT = (
    ("E01 ER 强门控 − 普通强门控", "E_Strong", "D_Strong"),
    ("E01 普通强门控 − 固定全更新", "D_Strong", "B_Global_h025"),
    ("E01 ER 强门控 − 固定全更新", "E_Strong", "B_Global_h025"),
    ("E02 旧对象 − 配对动作，普通", "OldObj_DStrong", "D_Strong"),
    ("E02 旧对象 − 配对动作，ER", "OldObj_EStrong", "E_Strong"),
    ("E03 选步长 − 固定步长，普通", "Step_DStrong", "D_Strong"),
    ("E03 选步长 − 固定步长，ER", "Step_EStrong", "E_Strong"),
    ("E04 硬门控 − 软门控，普通", "Binary_DStrong", "D_Strong"),
    ("E04 硬门控 − 软门控，ER", "Binary_EStrong", "E_Strong"),
    ("E05 近期方向 − 线性方向，普通", "Recent_D_Strong", "D_Strong"),
    ("E05 近期方向 − 线性方向，ER", "Recent_E_Strong", "E_Strong"),
    ("E05 近期方向 ER − 近期方向普通", "Recent_E_Strong", "Recent_D_Strong"),
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _inputs(root):
    final_path = root / "audit/selection_locked.json"
    annual_paths = {year: root / f"year_{year}/audit/selection_locked.json" for year in YEARS}
    cv_paths = {year: root / f"year_{year}/results/development_cv_summary.csv" for year in YEARS}
    comparison_path = root / "compare/paired_comparisons.csv"
    digests = {path: _sha256(path) for path in (
        final_path, *annual_paths.values(), *cv_paths.values(), comparison_path,
    )}
    final = json.loads(final_path.read_text())
    _require(
        final["status"] == "locked" and final["all_years_locked_before_outer_scoring"]
        and set(final["years"]) == set(YEARS)
        and final["development_companies_distinct"] == 45
        and final["development_company_years"] == sum(map(sum, FOLD_SIZES.values())),
        "The three-year selection lock is incomplete.",
    )
    selected, development_cv = {}, {}
    for year, path in annual_paths.items():
        annual = json.loads(path.read_text())
        _require(
            annual["status"] == "locked" and str(annual["year"]) == year
            and digests[path] == final["years"][year]["annual_lock_sha256"] and len(annual["selected"]) == 31,
            f"Annual selection record does not authenticate for {year}.",
        )
        selected[year] = annual["selected"]
        for row in _rows(cv_paths[year]):
            method, state = row["procedure"], row["state"]
            key = (year, method, state)
            _require(
                row["year"] == year and key not in development_cv and state in STATES
                and int(row["companies"]) == sum(FOLD_SIZES[year]) and int(row["nonempty_folds"]) == 5
                and abs(float(row["selected_development_IBS"]) - selected[year][method][f"IBS_{state}"]) < 1e-12,
                f"Invalid development CV summary for {year}/{method}/{state}.",
            )
            development_cv[key] = float(row["cv_IBS"])
    _require(len(development_cv) == 168, "The registered development CV rows are incomplete.")
    outer = {}
    for row in _rows(comparison_path):
        if row["months"] == "0":
            key = (row["scope"], row["method"], row["reference"], row["state"])
            _require(key not in outer, f"Duplicate outer loss record {key}.")
            outer[key] = row
    return final, selected, development_cv, outer, digests


def _development_method(use_years, method, state, selected, cv):
    units = [sum(FOLD_SIZES[year]) for year in use_years]
    total = sum(units)
    annual = [selected[year][method] for year in use_years]
    fit = sum(n * policy[f"IBS_{state}"] for n, policy in zip(units, annual)) / total
    if all((year, method, state) in cv for year in use_years):
        held = sum(n * cv[year, method, state] for n, year in zip(units, use_years)) / total
        return fit, held, "gate_company_cv"
    _require(all(policy["selection_pool_size"] == 0 for policy in annual),
             f"Missing gate CV rows for selected method {method}.")
    if all(policy["policy"] in {"fixed", "paired", "old_object"} for policy in annual):
        return fit, fit, "fixed_prediction_same_held_companies"
    return fit, None, "fold_specific_operator_swap_unavailable"


def _contrast_rows(selected, cv, outer):
    for mechanism, pairs in COMPARISONS.items():
        for method, reference in pairs:
            for scope, use_years in SCOPE_YEARS.items():
                for state in STATES:
                    holdout = outer[scope, method, reference, state]
                    _require(
                        holdout["bootstrap"] == "fixed_model_paired_company"
                        and holdout["bootstrap_reps"] == "1000"
                        and holdout["years_scored"] == "/".join(use_years),
                        f"Unexpected outer bootstrap or scope for {scope}/{method}/{reference}/{state}.",
                    )
                    fit, held, basis = _development_method(use_years, method, state, selected, cv)
                    ref_fit, ref_held, ref_basis = _development_method(use_years, reference, state, selected, cv)
                    cv_delta = held - ref_held if held is not None and ref_held is not None else None
                    record = dict(
                        mechanism=mechanism, scope=scope, months=0, method=method, reference=reference,
                        state=state, development_years="/".join(use_years),
                        development_company_years=sum(sum(FOLD_SIZES[year]) for year in use_years),
                        development_weight_unit="company" if len(use_years) == 1 else "company_year",
                        fit_IBS_method=fit, fit_IBS_reference=ref_fit, fit_difference=fit-ref_fit,
                        cv_IBS_method=held, cv_IBS_reference=ref_held, cv_difference=cv_delta,
                        cv_source_method=basis, cv_source_reference=ref_basis,
                        outer_company_count=int(holdout["companies"]), outer_week_count=int(holdout["weeks"]),
                        outer_difference=float(holdout["difference"]), outer_ci_low=float(holdout["CI_low"]),
                        outer_ci_high=float(holdout["CI_high"]), outer_bootstrap_reps=int(holdout["bootstrap_reps"]),
                    )
                    if state == "D":
                        _require(max(abs(record[name] or 0.0) for name in (
                            "fit_difference", "cv_difference", "outer_difference", "outer_ci_low", "outer_ci_high",
                        )) < 1e-12, f"Protected D differs for {scope}/{method}/{reference}.")
                    yield record


def _number(value, places=6, signed=False):
    if value is None:
        return "—"
    return f"{value:+.{places}f}".replace("-", "−") if signed else f"{value:.{places}f}".replace("-", "−")


def _interval(row, places=6):
    return "[" + ", ".join(_number(row[key], places) for key in ("outer_ci_low", "outer_ci_high")) + "]"


def _scaled(value):
    if value is None:
        return "—"
    return _number(value * 1e4, 3, signed=True) if abs(value * 1e4) >= 0.0005 else "0"


def _report(final, selected, records):
    joint = {(r["scope"], r["method"], r["reference"]): r for r in records if r["state"] == "joint"}

    def row(year, method, reference):
        return joint[year, method, reference]

    def delta(year, method, reference, key="outer_difference", places=6):
        return _number(row(year, method, reference)[key], places, signed=True)

    def table_cell(year, method, reference):
        current = row(year, method, reference)
        return " / ".join(_scaled(current[key]) for key in ("fit_difference", "cv_difference", "outer_difference"))

    spotlight = "\n".join(
        "| " + " | ".join((label, *(table_cell(year, method, reference) for year in YEARS))) + " |"
        for label, method, reference in SPOTLIGHT
    )
    overall = row("all", "E_Strong", "D_Strong")
    later = row("2024on", "E_Strong", "D_Strong")
    step_2025 = row("2025", "Step_EStrong", "Step_DStrong")
    recent_2024 = row("2024", "Recent_E_Strong", "Recent_D_Strong")
    d_step_recent = selected["2025"]["Step_DStrong"]["h_execute"]
    e_step_recent = selected["2025"]["Step_EStrong"]["h_execute"]
    annual_development = "、".join(str(sum(FOLD_SIZES[year])) for year in YEARS)
    fold_counts = "，".join(f"{year} 年 " + "／".join(map(str, FOLD_SIZES[year])) for year in YEARS)
    unique = "／".join(f"{count:,}" for count in UNIQUE_PREDICTIONS)
    boot = "／".join(map(str, BOOTSTRAP_ONLY_METHODS))
    return f"""# 冻结开发选择与时间外表现

固定步长的主对比 `E_Strong − D_Strong` 在全年度时间外完整可观察曲线上的联合 IBS 差为 {_number(overall['outer_difference'], 8)}，固定模型公司配对自助法 95% 区间为 {_interval(overall, 8)}。2023 年的开发五折与时间外点估计均偏向 ER，2025 年两者均偏向普通门控，2024 年线性动作饱和，预测完全重合。2024–2025 合并差为 {_number(later['outer_difference'], 8, signed=True)}，区间为 {_interval(later, 8)}。现有差异不足以区分两种强门控的跨年表现。

## 口径

- 每年用以前的 `certify` 公司作回顾性开发。每个公司的适用周先平均，随后公司等权。固定森林先平均叶预测，再在完整可观察曲线上计算联合 IBS。每年分别选参。五折由其余折公司重选门控，使用持出公司的曲线评分。开发拟合分数使用参与选择的全部开发公司。
- 三年分别有 {annual_development} 家开发公司，合计 {final['development_company_years']} 个公司年、{final['development_companies_distinct']} 家不同公司。同一公司跨年保持同一哈希折。折 0 至 4 的公司数分别为 {fold_counts}。2025 年折 3 的持出表现由一家公司的可观察周决定，在年度 CV 中占 1/{sum(FOLD_SIZES['2025'])}。五折按公司聚合，折内公司数不等且训练部分重叠。年度均值无法将差异归因于这个单公司折。
- 锁内预先固定的全更新、计数门控、零更新和 canonical 配置对五折具有相同的冻结预测，汇总对比沿用这些公司的固定评分。随另一算子选择而确定的三项同参数互换缺少对应的逐折选参评分，CSV 的 CV 差留空。
- 开发跨年描述以年度公司数加权，单位为公司年。时间外跨年先汇总同一公司的所有适用周，再使不同公司等权，共 {overall['outer_company_count']:,} 家公司、{overall['outer_week_count']:,} 个公司周。时间外表使用月标记 0 的完整可观察曲线。区间是各对比的固定模型公司配对自助法区间，属于单项区间。
- 每年各记录 {REGISTERED_CANDIDATES:,} 个候选，合计 {len(YEARS)*REGISTERED_CANDIDATES:,} 条。去重复算后分别为 {unique} 套计分预测，合计 {sum(UNIQUE_PREDICTIONS):,} 套。每年保留 {len(selected['2023'])} 个报告方法，另存 {boot} 个参数重选专用模型。

## 五项机制的同口径对照

各格依次为开发拟合／开发五折／时间外联合 IBS 差，单位为 10⁻⁴。按左方法减右方法取差，负值偏向左方法。

| 预注册对比 | 2023 | 2024 | 2025 |
| --- | ---: | ---: | ---: |
{spotlight}

**E01 固定动作下的合成规则。** 2023 年两类强门控的时间外损失均低于冻结基准，固定全更新和计数门控的点估计又低于两类强门控。2025 年两类强门控相对冻结基准在开发拟合均改善，五折和时间外则同时变差。以固定全更新为参照，2025 年时间外两类强门控的点估计均更低，与当年的开发五折方向相反。全年度对比中，两类强门控相对计数门控的时间外损失差为 {delta('all', 'D_Strong', 'C_Count_h025')} 和 {delta('all', 'E_Strong', 'C_Count_h025')}。两条固定模型配对区间的下限均为正。ER 与严格普通合成的同参数对照及 canonical 对照均没有跨年度一致的改善。

**E02 配对动作证据与旧对象证据。** 2023 年固定执行步长时，用 g(1) 替代 g(.25) 的两类门控在开发五折和时间外均变差，两条时间外固定模型区间均在零上方。2025 年开发拟合仍偏向 g(.25)，五折和时间外点估计都改为偏向 g(1)，两个时间外区间均含零。该对照的评价单位为冻结森林的完整曲线损失。

**E03 扩大步长选择。** 2023 年全开发拟合为两类方法均选 h={selected['2023']['Step_DStrong']['h_execute']:g}。2025 年选普通 h={d_step_recent:g}、ER h={e_step_recent:g}。2024 年的线性动作在所有步长下恒等，字典序选出的 h={selected['2024']['Step_DStrong']['h_execute']:g} 没有可执行动作。2023 年两类方法相对各自固定步长在开发拟合、五折和时间外方向一致。2025 年全开发拟合仍显示大步长收益，五折相对各自固定步长的差为 {delta('2025', 'Step_DStrong', 'D_Strong', 'cv_difference')} 和 {delta('2025', 'Step_EStrong', 'E_Strong', 'cv_difference')}，时间外分别为 {delta('2025', 'Step_DStrong', 'D_Strong')} 和 {delta('2025', 'Step_EStrong', 'E_Strong')}。扩大步长的 2025 年 ER 相对同预算普通门控差为 {_number(step_2025['outer_difference'], signed=True)}，单项配对区间为 {_interval(step_2025)}。全年度两个选步长版本相对其固定版本的点估计较低，区间均含零。

**E04 硬门控。** 2025 年将门控改为固定 0.5 阈值后，两类方法相对各自软门控在开发五折和时间外的点估计同时改善。2023 年普通硬门控略差，ER 硬门控在五折略差、时间外略好。2025 年比较两种硬门控时，ER 相对普通在五折略好，时间外损失差为 {delta('2025', 'Binary_EStrong', 'Binary_DStrong')}，且区间含零。跨年方向不足以确定硬阈值有稳定增益。

**E05 近期替代方向。** 2023 和 2025 年两类近期方向相对各自线性方向的配对差均为零。2024 年线性方向已达到可行端点。换为近期方向后，固定全更新时间外差为 {delta('2024', 'Recent_Global_h025', 'B_Global_h025')}，强门控后相对线性基准的差为 {delta('2024', 'Recent_D_Strong', 'D_Strong')}（普通）和 {delta('2024', 'Recent_E_Strong', 'E_Strong')}（ER）。两条区间均含零。开发拟合显示微小改善，两个五折差均为正，分别为 {delta('2024', 'Recent_D_Strong', 'D_Strong', 'cv_difference')} 和 {delta('2024', 'Recent_E_Strong', 'E_Strong', 'cv_difference')}。近期方向内 ER 相对普通的正向五折差在时间外反转为 {_number(recent_2024['outer_difference'])}，区间为 {_interval(recent_2024)}。替代方向检验了 2024 年可执行动作，泛化收益仍未识别。

汇总 CSV 按年度和两个合并范围提供 S、D、R 及联合 IBS 差。配对退市差经核验为零至浮点容差内。输入为各年 `results/development_cv_summary.csv`、各年及三年度 `audit/selection_locked.json`、`compare/paired_comparisons.csv`。所有时间外对比沿用已锁定方法。
"""


def run(root):
    """Write descriptive post-score outputs using public aggregate inputs."""
    root = Path(root).resolve()
    final, selected, development_cv, outer, hashes = _inputs(root)
    records = list(_contrast_rows(selected, development_cv, outer))
    _require(len(records) == 800, "The development-transfer ledger is incomplete.")
    with io.StringIO(newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
        csv_body = output.getvalue()
    report = _report(final, selected, records)
    _require(all(_sha256(path) == sha for path, sha in hashes.items()), "A source aggregate changed during analysis.")
    analysis = root / "analysis"
    analysis.mkdir(exist_ok=True)
    bodies = {"development_transfer_summary.csv": csv_body, "development_notes_zh.md": report}
    with TemporaryDirectory(prefix=".development_analysis_", dir=analysis) as temporary:
        for name, body in bodies.items():
            target = analysis / name
            if target.exists() and target.read_bytes() == body.encode("utf-8"):
                continue
            staged = Path(temporary) / name
            staged.write_text(body, encoding="utf-8", newline="")
            staged.replace(target)
    audit = dict(status="passed", stage="postscore_descriptive", rows=len(records),
                 outputs={name: _sha256(analysis / name) for name in bodies})
    print(json.dumps(audit), flush=True)
    return audit


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    run(parser.parse_args().run)

