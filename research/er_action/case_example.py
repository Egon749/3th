"""Recompute an anonymized training example using the registered canonical gates."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

if __package__:
    from .gates import UPDATE, compute_gates
else:
    from gates import UPDATE, compute_gates


H = 0.25
CASE = "Example_01"
STATES = ("S", "D", "R", "joint")
FOCAL = {"Keep": 1, "Update": 2, "Theta": 3, "Phi": 7}
SCORES = [f"{prefix}_{state}" for prefix in ("loss_B", "loss_U", "g") for state in STATES]
AGGREGATES = [f"{prefix}_{state}" for prefix in ("mean", "std") for state in STATES]
PANEL_COLUMNS = ["leaf", "panel", "candidate_same", "n_action", *AGGREGATES]
FILTERS = [("h", "==", H), ("direction", "==", "linear")]


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _snapshot(path):
    with path.open("rb") as handle:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(handle, "sha256").hexdigest()}


def _pick(archives):
    fallback = None
    for year, archive in sorted(archives.items()):
        summary = pd.read_parquet(
            archive, columns=PANEL_COLUMNS, filters=FILTERS,
        ).set_index(["leaf", "panel"]).sort_index()
        _require(summary.index.is_unique, "The archived panel grid contains duplicate keys")
        counts = summary.n_action.unstack("panel")
        _require(counts.columns.tolist() == [0, 1] and counts.notna().all().all(),
                 "The archived panel grid is incomplete")
        direction_ok = ~summary.candidate_same.unstack("panel").any(axis=1)
        eligible = counts.index[(counts >= 3).all(axis=1) & direction_ok]
        if len(eligible) == 0:
            continue
        if fallback is None:
            fallback = (year, int(eligible[0]), False, summary.loc[eligible[0]].reset_index())
        means = summary.mean_joint.unstack("panel").loc[eligible]
        _require(np.isfinite(means.to_numpy()).all(), "Nonfinite eligible archived mean")
        opposing = means.index[np.sign(means[0]) * np.sign(means[1]) == -1]
        if len(opposing) > 0:
            return year, int(opposing[0]), True, summary.loc[opposing[0]].reset_index()
    _require(fallback is not None, "No training leaf has 3 action-evaluable companies in each panel")
    return fallback


def _vector(a):
    return {state: float(value) for state, value in zip(STATES, a, strict=True)}


def _panel_summary(companies, archived, tol):
    _require(not companies.code.duplicated().any(), "Company repeated across the selected panel rows")
    _require(companies.panel.isin([0, 1]).all(), "Unexpected source panel")
    outputs, max_error = [], 0.0
    for panel in (0, 1):
        eligible = companies.loc[companies.panel.eq(panel) & companies.action_evaluable, SCORES]
        archived_panel = archived.loc[archived.panel.eq(panel)].iloc[0]
        size = len(eligible)
        _require(size == archived_panel.n_action and size >= 3, "Archived panel count did not reconcile")
        _require(np.isfinite(eligible.to_numpy()).all(), "An eligible company has nonfinite scores")
        baseline = eligible[[f"loss_B_{state}" for state in STATES]].to_numpy()
        action = eligible[[f"loss_U_{state}" for state in STATES]].to_numpy()
        gains = eligible[[f"g_{state}" for state in STATES]].to_numpy()
        means, stds = gains.mean(axis=0), gains.std(ddof=1, axis=0)
        saved = archived_panel[AGGREGATES].to_numpy(dtype=float)
        error = max(
            float(np.max(np.abs(np.r_[means, stds] - saved))),
            float(np.max(np.abs(gains - (baseline - action)))),
            max(float(np.max(np.abs(scores[:, :3].sum(axis=1) - scores[:, 3])))
                for scores in (baseline, action, gains)),
        )
        _require(error <= tol, "Company gain, Brier components or archived panel summary did not reconcile")
        max_error = max(error, max_error)
        outputs.append({
            "panel": f"Panel_{panel + 1}",
            "n_action": size,
            "baseline_loss_mean": _vector(baseline.mean(axis=0)),
            "actual_U_h_loss_mean": _vector(action.mean(axis=0)),
            "gain_mean": _vector(means),
            "gain_std_ddof1": _vector(stds),
        })
    return outputs, max_error


def _gate_details(panels, canonical, tol):
    mean = [[p["gain_mean"]["joint"] for p in panels]]
    std = [[p["gain_std_ddof1"]["joint"] for p in panels]]
    n = [[p["n_action"] for p in panels]]
    er, strict, _, diag = compute_gates(mean, std, n, H, canonical, [False])
    ordinary = tuple(FOCAL)[:3]
    labels = {value: name for name, value in FOCAL.items()} | {0: "Empty"}
    conjunction = dict.fromkeys(labels.values(), 0.0)
    products = []
    for i, (left, a) in enumerate(FOCAL.items()):
        for j, (right, b) in enumerate(FOCAL.items()):
            mass = float(diag["rawstate"][0, 0, i] * diag["rawstate"][0, 1, j])
            intersection = labels[a & b]
            conjunction[intersection] += mass
            products.append({
                "left": left, "right": right, "intersection": intersection, "product": mass,
            })
    Z = 1 - conjunction["Empty"] - conjunction["Phi"]
    _require(Z > 0 and diag["er_defined"][0], "Canonical example has no defined ER result")
    normalized = {name: conjunction[name] / Z for name in ordinary}
    r_star = float(1 - np.prod(1 - diag["r"][0]))
    weights = diag["eta"][0] * (diag["phi"][0, ::-1] + 0.5 * diag["eta"][0, ::-1])
    direct_strict = np.average(diag["beta"][0], axis=0, weights=weights)
    error = max(
        abs(Z - diag["er_denominator"][0]),
        abs(conjunction["Empty"] - diag["conflict"][0]),
        abs(conjunction["Phi"] - diag["phi_joint"][0]),
        abs(r_star * normalized["Update"] - er[0]),
        abs(r_star * direct_strict[UPDATE] - strict[0]),
        float(np.max(np.abs(np.array(list(normalized.values())) - diag["er_mass"][0]))),
        float(np.max(np.abs(direct_strict - diag["strict_mass"][0]))),
        abs(sum(conjunction.values()) - 1),
    )
    _require(error <= tol, "Independent focal intersections and canonical operator did not reconcile")
    for i, panel in enumerate(panels):
        panel.update({
            "standard_error": float(diag["se"][0, i]),
            "signed_commitment": float(diag["signed"][0, i]),
            "beta": dict(zip(ordinary, diag["beta"][0, i].tolist(), strict=True)),
            "r": float(diag["r"][0, i]),
            "eta": float(diag["eta"][0, i]),
            "phi": float(diag["phi"][0, i]),
            "extended_mass": dict(zip(FOCAL, diag["rawstate"][0, i].tolist(), strict=True)),
        })
    return {
        "panel_disagreement": float(diag["disagreement"][0]),
        "pairwise_intersections": products,
        "conjunction_raw": conjunction,
        "raw_conflict": conjunction["Empty"],
        "conditional_conflict": float(diag["conditional_conflict"][0]),
        "removed_phi_mass": conjunction["Phi"],
        "normalizer_Z": Z,
        "normalized_ER_mass": normalized,
        "normalized_strict_mass": dict(zip(ordinary, direct_strict.tolist(), strict=True)),
        "r_star": r_star,
        "ER_gate": float(er[0]),
        "strict_gate": float(strict[0]),
        "ER_effective_step": H * float(er[0]),
        "strict_effective_step": H * float(strict[0]),
        "independent_operator_max_error": float(error),
    }


def _curves(B, T, edges, gates, tol):
    _require(edges.ndim == 1 and len(edges) > 0
             and np.array_equal(edges, 30 * np.arange(1, len(edges) + 1)),
             "Expected frozen 30-day elapsed grid")
    _require(B.shape == T.shape == (len(edges), 3) and not np.array_equal(B, T),
             "Selected leaf lacks the archived nonzero action")
    d = T - B
    predictions = {
        "B": B,
        "T": T,
        "U_h": B + H * d,
        "Canonical_ER": B + gates["ER_effective_step"] * d,
        "Canonical_Strict": B + gates["strict_effective_step"] * d,
    }
    elapsed = np.r_[0, edges].astype(int)
    all_rows, checks = [], {}
    for name, P in predictions.items():
        P = np.vstack(([1.0, 0.0, 0.0], P))
        _require(np.isfinite(P).all(), "Nonfinite probability in the example")
        result = {
            "min_probability": float(P.min()),
            "max_probability": float(P.max()),
            "max_abs_sum_minus_one": float(np.max(np.abs(P.sum(axis=1) - 1))),
            "min_D_or_R_increment": float(np.diff(P[:, 1:], axis=0).min()),
            "max_S_increment": float(np.diff(P[:, 0]).max()),
            "max_D_plus_R": float(P[:, 1:].sum(axis=1).max()),
            "D_matches_B_exactly": bool(np.array_equal(P[1:, 1], B[:, 1])),
        }
        _require(
            result["min_probability"] >= -tol and result["max_probability"] <= 1 + tol
            and result["max_abs_sum_minus_one"] <= tol and result["min_D_or_R_increment"] >= -tol
            and result["max_S_increment"] <= tol and result["max_D_plus_R"] <= 1 + tol
            and result["D_matches_B_exactly"], f"Probability constraints failed for {name}",
        )
        checks[name] = result
        frame = pd.DataFrame(P, columns=STATES[:3]).assign(example=CASE, curve=name, elapsed_day=elapsed)
        all_rows.append(frame[["example", "curve", "elapsed_day", *STATES[:3]]])
    return pd.concat(all_rows, ignore_index=True), checks, float(np.max(np.abs(d)))


def _report(public):
    summary = public["operators"]
    panel_lines = "\n".join(
        f'| {p["panel"]} | {p["n_action"]} | {p["baseline_loss_mean"]["joint"]:.12g} | '
        f'{p["actual_U_h_loss_mean"]["joint"]:.12g} | {p["gain_mean"]["joint"]:.12g} | '
        f'{p["gain_std_ddof1"]["joint"]:.12g} | {p["r"]:.12g} |'
        for p in public["panels"]
    )
    p = public["parameters"]
    return f"""# {CASE} 训练期匿名叶复算

从各年度冻结训练缓存按年、叶序号升序，优先取 Linear 恢复方向非零、两个面板各至少三家且小步收益均值异号的首个叶。若无异号叶，取满足非零方向和公司数条件的首个叶。本例使用预注册 Canonical_ER 与 Canonical_Strict 参赛点，参数为 $c={p["c"]},\\ t={p["temp"]},\\ d={p["deadzone"]},\\ b={p["disagreement_penalty"]}$，共同步长 $h={H}$。B 为冻结的 Protected_linear，T 按尾端容量向冻结 Linear_curve 的恢复曲线移动，D 使用 Pooled。

公司整组在该树 bootstrap 外。归档公司收益先按周的日历可观测时长积分后除以时长，再在公司内对适用周平均。面板对公司等权。联合 Brier 是 $S,D,R$ 三项之和，归一化后为无量纲分数，正收益表示小步曲线 $U_h$ 的损失低于 B。面板只使用预测方向在可评分时段有正积分平方的公司。旧版全局候选选择曾用过训练 OOF 结局，这里的树外收益以冻结 B/T 为条件，用于说明门控机制。

| 面板 | 公司数 | B 联合 IBS | 实际小步联合 IBS | 配对收益均值 | 公司间样本标准差 | 可靠度 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{panel_lines}

1. 用 JSON 中的精度复算。对每个面板计算 $SE=s/\\sqrt n$，令 $\\Delta=|\\mu_1-\\mu_2|$。带符号承诺为 $z=\\mathrm{{sgn}}(\\mu)\\tanh((|\\mu|-d\\,SE)_+ / [t(SE+.01h+b\\Delta)])$。Keep 取 $(-z)_+$，Update 取 $z_+$，Theta 取 $1-|z|$。
2. 令 $r=n/(n+c)$、$\\eta=.5/(1.5-r)$、$\\phi=1-\\eta$。普通焦元质量是 $\\eta\\beta$，预留焦元 Phi 质量是 $\\phi$。枚举两面板 16 个焦元对的相交与乘积。空集冲突为 {summary["raw_conflict"]:.12g}，仍留在 Phi 的质量为 {summary["removed_phi_mass"]:.12g}。剔除两者后归一化分母 $Z={summary["normalizer_Z"]:.12g}$。
3. ER 的最终门控为 $r_*m_U$，其中 $r_*=1-\\prod_j(1-r_j)={summary["r_star"]:.12g}$，得到 {summary["ER_gate"]:.12g}。严格普通算子共用面板与激活质量。令 $p_{{10}}=\\eta_1\\phi_2$、$p_{{01}}=\\phi_1\\eta_2$、$p_{{11}}=\\eta_1\\eta_2$，将单激活的 $p_{{10}}\\beta_1+p_{{01}}\\beta_2$ 与双激活的 $p_{{11}}(\\beta_1+\\beta_2)/2$ 相加，再除以三个激活概率之和。其 Update 质量同乘 $r_*$，得到门控 {summary["strict_gate"]:.12g}。未承诺的 Theta 在这个点决策中读回 Keep。
4. 在 CSV 每个时间点用相同的 $B,T$ 复算 $U_h=B+h(T-B)$ 和两个 $B+hG(T-B)$。elapsed_day 是从周观察点起算的天数。D 和 R 是累计发生概率，S 为截至该时点尚无首事件的概率。JSON 记录每条曲线的概率边界、和为一、时间单调与 D 逐点一致的核验。

[聚合复算 JSON](results/case_example.json) · [完整曲线 CSV](results/case_curve.csv)
"""


def run(root):
    """Read the frozen training cache and emit separated public and private case files."""
    root = Path(root)
    protocol = json.loads(Path(__file__).with_name("protocol.json").read_text(encoding="utf-8"))
    canonical = protocol["canonical"]
    score_tol, probability_tol = (protocol[key] for key in ("score_tolerance", "probability_tolerance"))
    panel_archives = {
        year: root / "cache" / f"year_{year}" / "private" / "leaf_panel_gains.parquet"
        for year in protocol["years"]
    }
    snapshots = {path: _snapshot(path) for path in panel_archives.values()}
    year, leaf, opposing, archived = _pick(panel_archives)
    selected_cache = panel_archives[year].parent
    company_path = selected_cache / "leaf_company_gains.parquet"
    curve_path = selected_cache / "development.npz"
    snapshots.update({path: _snapshot(path) for path in (company_path, curve_path)})
    companies = pd.read_parquet(
        company_path, columns=["code", "panel", "n_weeks", "n_weeks_scorable", "action_evaluable", *SCORES],
        filters=FILTERS + [("leaf", "==", leaf)],
    )
    panels, score_error = _panel_summary(companies, archived, score_tol)
    recomputed_signs = np.sign([p["gain_mean"]["joint"] for p in panels])
    _require(bool(recomputed_signs.prod() == -1) == opposing, "Recomputed panel signs did not reconcile")
    gates = _gate_details(panels, canonical, probability_tol)
    with np.load(curve_path, allow_pickle=False) as cache:
        curves, curve_checks, max_direction = _curves(
            cache["B"][leaf], cache["T"][leaf], cache["edges"], gates, probability_tol,
        )
        selected_locator = {key: int(cache[f"leaf_{key}"][leaf]) for key in ("seed", "tree", "node")}
    _require(all(_snapshot(path) == before for path, before in snapshots.items()),
             "One of the frozen training inputs changed during example construction")
    public = {
        "example": CASE,
        "source": "conditional training-side recent company OOB",
        "parameter_status": "registered canonical comparison",
        "step_h": H,
        "parameters": canonical,
        "direction": "linear",
        "opposing_panel_means": opposing,
        "panels": panels,
        "operators": gates,
        "probability_checks": curve_checks,
        "probability_tolerance": probability_tol,
        "max_absolute_B_to_T_direction": max_direction,
        "archived_score_reconciliation_max_error": score_error,
        "frozen_cache_inputs_unchanged": True,
    }
    private = {
        "example": CASE,
        "deployment_year": year,
        "leaf": leaf,
        **selected_locator,
        "inputs": {str(path.relative_to(root)): info for path, info in snapshots.items()},
    }
    public_path, private_path = root / "examples", root / "private" / "case_example"
    _require(not public_path.exists() and not private_path.exists(), "Example output already exists")
    private_path.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix=".case-example-", dir=root) as temporary:
        staging = Path(temporary)
        publish, restricted = staging / "examples", staging / "case_example"
        (publish / "results").mkdir(parents=True)
        restricted.mkdir(mode=0o700)
        (publish / "results/case_example.json").write_text(
            json.dumps(public, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8",
        )
        curves.to_csv(publish / "results/case_curve.csv", index=False)
        (publish / "case_example.md").write_text(_report(public), encoding="utf-8")
        companies.to_parquet(restricted / "selected_company_gains.parquet", index=False)
        archived.to_csv(restricted / "archived_panel_rows.csv", index=False)
        (restricted / "selection_and_input_hashes.json").write_text(
            json.dumps(private, indent=2, allow_nan=False) + "\n", encoding="utf-8",
        )
        restricted.rename(private_path)
        try:
            publish.rename(public_path)
        except OSError:
            private_path.rename(restricted)
            raise
    return public


def _selftest():
    protocol = json.loads(Path(__file__).with_name("protocol.json").read_text(encoding="utf-8"))
    B = np.array([[0.60, 0.20, 0.20], [0.45, 0.25, 0.30], [0.30, 0.30, 0.40]])
    T = np.array([[0.55, 0.20, 0.25], [0.37, 0.25, 0.38], [0.20, 0.30, 0.50]])
    with TemporaryDirectory(prefix="example-selftest-") as temporary:
        for include_opposition in (True, False):
            root = Path(temporary) / str(include_opposition)
            for year in protocol["years"]:
                private = root / "cache" / f"year_{year}" / "private"
                private.mkdir(parents=True)
                rows, summaries = [], []
                for leaf in (0, 1):
                    for panel in (0, 1):
                        opposite = include_opposition and leaf == panel == 1
                        gain = (-1 if opposite else 1) * np.array([0.014, 0.018, 0.023])
                        loss_B = np.tile([0.2, 0.15, 0.15, 0.5], (3, 1))
                        delta = gain[:, None] * np.array([0.5, 0, 0.5, 1])
                        row = dict(leaf=leaf, panel=panel, h=H, direction="linear")
                        summaries.append({
                            **row, "n_action": 3, "candidate_same": False,
                            **{f"mean_{k}": v for k, v in zip(STATES, delta.mean(axis=0), strict=True)},
                            **{f"std_{k}": v for k, v in zip(STATES, delta.std(axis=0, ddof=1), strict=True)},
                        })
                        rows.append(pd.DataFrame(
                            np.column_stack((loss_B, loss_B - delta, delta)), columns=SCORES,
                        ).assign(
                            **row, code=[f"FIXTURE_PRIVATE_{panel}{i}" for i in range(3)],
                            n_weeks=1, n_weeks_scorable=1, action_evaluable=True,
                        ))
                pd.DataFrame(summaries).to_parquet(private / "leaf_panel_gains.parquet", index=False)
                pd.concat(rows).to_parquet(private / "leaf_company_gains.parquet", index=False)
                np.savez(private / "development.npz", edges=np.array([30, 60, 90]),
                         B=np.stack([B, B]), T=np.stack([T, T]), leaf_seed=[7, 7],
                         leaf_tree=[8, 8], leaf_node=[10, 11])
            public = run(root)
            assert public["opposing_panel_means"] == include_opposition
            assert public["example"] == CASE and all(p["n_action"] == 3 for p in public["panels"])
            example = root / "examples"
            public_json = (example / "results/case_example.json").read_text(encoding="utf-8")
            assert not any(key in public_json for key in ('"seed"', '"tree"', '"node"', '"deployment_year"',
                                                            '"leaf"', 'FIXTURE_PRIVATE_'))
            csv = pd.read_csv(example / "results/case_curve.csv")
            assert csv.shape == (20, 6)
            order = ["S", "D", "R"]
            published = {key: frame[order].to_numpy() for key, frame in csv.groupby("curve")}
            for method, gate_name in (("Canonical_ER", "ER_gate"), ("Canonical_Strict", "strict_gate")):
                released = published["B"] + H * public["operators"][gate_name] * (published["T"] - published["B"])
                np.testing.assert_allclose(released, published[method], rtol=0, atol=1e-15)
            hidden = json.loads((root / "private/case_example/selection_and_input_hashes.json").read_text())
            assert hidden["deployment_year"] == min(protocol["years"])
            assert hidden["leaf"] == int(include_opposition)
    return {"status": "passed", "opposing_and_fallback_cases": 2, "outer_data_read": False}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", type=Path, help="the new run directory containing frozen training caches")
    mode.add_argument("--self-test", action="store_true")
    args = cli.parse_args()
    if args.self_test:
        result = _selftest()
    else:
        public = run(args.run)
        result = {"status": "passed", "example": public["example"],
                  "anonymous_results": "examples/results", "outer_data_read": False}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
