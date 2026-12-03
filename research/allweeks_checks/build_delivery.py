"""Build the aggregate execution note only after independent verification passes."""
from pathlib import Path
import argparse
import json
import pandas as pd

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root', type=Path, required=True)
ROOT = parser.parse_args().root
P = ROOT / 'repo/research/phase_compare'
verification = json.loads((P / 'independent_validation.json').read_text())
assert verification['status'] == 'passed' and not verification['changed_input_files']
scores = pd.read_csv(P / 'phase_scores.csv', dtype={'year': str})
pairs = pd.read_csv(P / 'phase_paired.csv', dtype={'year': str})
extra = pd.read_csv(P / 'evidence_paired_comparators.csv', dtype={'year': str})
calibration = pd.read_csv(P / 'phase_calibration.csv', dtype={'year': str})
chosen = ['B-grid', 'first:Pooled', 'allg:Pooled', 'allleaf:Pooled']
primary = scores[(scores.year == 'all') & (scores.phase == 'all') & (scores.state == 'joint') & scores.months.isin([6, 12]) & scores.method.isin(chosen)]
primary = primary.pivot(index='method', columns='months', values='company').reindex(chosen)
delta = pairs[(pairs.year == 'all') & (pairs.phase == 'all') & (pairs.state == 'joint') & pairs.months.isin([6, 12]) & pairs.method.isin(chosen)][['months', 'method', 'difference', 'relative', 'CI_low', 'CI_high']]
cal = calibration[(calibration.year == 'all') & (calibration.months == 6) & calibration.phase.isin(['0-3', '3-6']) & calibration.method.isin(chosen)][['phase', 'method', 'state', 'O_over_E_company', 'companies', 'weeks']]
readout = extra[(extra.year == 'all') & (extra.phase == 'all') & (extra.state == 'joint') & (extra.method == 'allg:Evidence_param')][['months', 'reference', 'difference', 'CI_low', 'CI_high', 'companies']]
population = scores[(scores.year == 'all') & (scores.phase == 'all') & (scores.state == 'joint') & (scores.method == 'B-grid')][['months', 'companies', 'weeks']]
def table(x, index=False):
    try:
        return x.to_markdown(index=index, floatfmt='.6f')
    except ImportError:
        return '```\n' + x.round(6).to_string(index=index) + '\n```'
reconstruction = max(x['max_reconstruction_error'] for x in verification['checks'])
mass = max(x['max_probability_sum_error'] for x in verification['checks'])
text = f'''# 第 1 步：全周取样对照的执行与结论

基于 `b9934ebd52b4dbccf597e077af49c6344eaf7396` 应用用户提供的 `fdrsf_allweeks_step1.patch`。
补丁 SHA-256：`{verification['source_patch_sha256']}`。

主分析固定为 `all_global`，`all_leaf` 为敏感性分析。Lemon Slurm 作业 2906 已运行两种口径；独立核验由作业 2907 开始、2908 完成。2907 的三年 all_global 数值比对已经通过，随后因写审计记录时缺少附件 ZIP 路径而退出；2908 核对已保存结果与模型哈希，补齐原附件引用并完成剩余核验。完整相位表见 [phase_summary.md](phase_summary.md)，实际作业状态见 [slurm_jobs.json](slurm_jobs.json)。

## 主要结果

全周加权明显缩小了首次 landmark 版本相对 B-grid 的预测差距。Pooled 的 6 个月联合 IBS 相对差从 **+17.50%** 变为 **−1.50%**，12 个月从 **+22.79%** 变为 **+0.68%**。这支持训练取样及其配套权重是原先大幅性能差距的重要来源。

| 方法 | 6 个自然月 | 12 个自然月 |
|---|---:|---:|
''' + '\n'.join(f'| {method} | {row[6]:.6f} | {row[12]:.6f} |' for method, row in primary.iterrows()) + f'''

以下为相对 B-grid 的配对差（负值较好）；relative 为比例，配对区间固定模型、重采样公司 1,000 次，种子为 20261202：

{table(delta)}

0–3 月相位的 6 个月退市 O/E 从 5.476 降至 2.394，恢复 O/E 从 5.706 降至 1.505；3–6 月相位分别从 3.930 降至 1.690、从 3.970 降至 0.968。全周结果接近 B-grid，但 0–3 月退市 O/E 仍明显高于 1，不能称为已充分校准。

{table(cal)}

## 参数证据相对普通组合

在主口径内，Evidence_param 相对 Pooled、Fixed 的 6、12、18 个月联合 IBS 配对区间均包含 0，没有显示这些期限上的稳定增益。24 个月的差值为负，但仅覆盖 2023/2024 年的 81 家成熟公司，不能转而将其作为本轮的主要判断依据。相对 V1_Evidence，6 个月较好，12、18、24 个月较差，保留这一不一致结果。

{table(readout)}

## 样本与解释边界

“全周”指叶内训练资料使用全部符合条件的 in-bag 周；评分仍沿用每个自然月期限的日历成熟规则。8,812 个评价公司周并不在所有期限都有成熟结局。公司内先平均适用周，再公司等权；周等权结果另见 phase_scores.csv 的 week 列。

{table(population)}

2025 年 18 个月仅有 201 个成熟公司周、52 家公司：0–3 月相位 45 周，9–12 月相位 156 周，其余两个相位没有成熟周。2025 年没有 24 个月评分。相位是到下一个 4 月 30 日的天数除以 30.4375；评分的 6/12/18/24 月仍按自然月计算。

这个对照同时增加周覆盖并采用 bootstrap 次数加权：first 为每叶每公司首次周、权重 1；all_global 为 bootstrap 次数/公司训练期周数，all_leaf 为 bootstrap 次数/公司在本叶周数。两种全周方案再按叶内不同公司数统一缩放。因此不能把全部变化单独归因于相位，也不能认为缩放后重叠周记录已成为独立观测；这里使用加权分段似然作为固定估计构造。

树结构、输入、路由、来源划分、rho、30 日网格和外层平均权重保持冻结。rho_old 为 2023/2024 年 0.9、2025 年 0.8，rho_recent 均为 1；没有搜索新 rho 或按结果选择主口径。原模型文件仍是首次 landmark 冻结版；全周成员模型、预测和公司级评分保存于 Lemon 独立运行目录。

## 核验与复跑

独立核验从原训练记录、bootstrap 和路由重算权重、暴露及两类事件质量；两种方案的 6 个年度运行均通过。原生 AJ、B-grid、V1_Evidence 的私有逐周评分与冻结版本逐项完全相同。全部 67 份冻结输入的 SHA-256 未改变。

24 个年度—方法组合的最大精确二阶重构误差为 {reconstruction:.4g}，最大概率和误差为 {mass:.4g}，路径变量数均不超过 2。概率与单调性在 1e-12 容差内通过；最小概率约 −1.35e−14、最小 CIF 增量约 −1.11e−16，属于冻结参考续接的浮点舍入，没有加概率地板。连续参数求解另与附件原实现核对，详见各口径的 original_solver_crosscheck.csv。

首次口径直接复用已核验的冻结评分；其相位汇总 420 项与原汇总最大差异为 1.11e−16。全周相位汇总各 240 项也与各自完整评分一致。未重训森林，未重跑旧支持诊断。

```bash
cd research
export FROZEN_RUN=/absolute/path/to/validation_full
export V1_ROOT="$FROZEN_RUN/private/input_v1"
mkdir -p logs
sbatch run_allweeks.slurm
```

从 `b9934eb` 复跑需先应用本补丁。输出目录必须不存在或为空。该命令实际运行两种叶估计、逐周预测评分、概率与二阶核验，再生成 phase_compare。相位评分需要冻结私有 scores_*.parquet，公开汇总不能代替这些记录。公开交付只含代码、汇总及核验记录。
'''
(P / 'execution_notes_zh.md').write_text(text, encoding='utf-8')
print(P / 'execution_notes_zh.md')
