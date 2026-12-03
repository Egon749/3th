# 研究复算目录

本目录同步已完成的固定森林参数证据比较代码、配置、公开叶充分统计与汇总结果。完整中文报告位于 ../docs/report_zh.html。

在仓库根目录运行：

```bash
python research/run_comparison.py --mode light --output replay_light
python research/run_comparison.py --mode full --v1-root /path/to/fdrsf_reliability_rho_v1_20261202 --output replay_full --workers 3
```

轻量模式重算叶参数、叶曲线及配对区间，不重新推断企业风险集；完整模式要求 audit/input_manifest.json 列出的45个冻结私有输入，并核对哈希。全部输出目录必须为空。

若需使用 Slurm，脚本中的节点和Python路径对应实际执行的 Lemon 环境。原始输入和公司明细不在 GitHub。

参数支持、原生积分、公司权重、尾部续接与统计解释详见仓库首页及中文报告。

## 取样口径对照（第 1 步：全部周 + 公司权重）

冻结版本每叶每公司只取首次合格 landmark。这样训练样本集中在刚戴帽的时点，而评价周分布在全年各个位置。下面的对照只改变叶内训练样本，树结构、分段风险率、来源划分、冻结 ρ、参考续接和评分口径都保持不变。

```bash
# 在 research/ 目录下；--sampling 默认 first，即冻结版本，结果逐位不变
python run_comparison.py --mode full --v1-root private/input_v1 --output allweeks_all_global --workers 3 --sampling all_global
python run_comparison.py --mode full --v1-root private/input_v1 --output allweeks_all_leaf   --workers 3 --sampling all_leaf
python code/phase_report.py --run first=validation_full --run allg=allweeks_all_global --run allleaf=allweeks_all_leaf --output phase_compare
# 或：sbatch run_allweeks.slurm（FROZEN_RUN、V1_ROOT 可用环境变量覆盖）
```

| `--sampling` | 叶内样本 | 每周权重 |
|---|---|---|
| `first` | 每公司首次合格 in-bag landmark | 1（冻结版本） |
| `all_global` | 全部 in-bag 周 | bootstrap 次数 / 该公司训练期周数 n_i，与评分时“公司内平均、公司等权”一致 |
| `all_leaf` | 全部 in-bag 周 | bootstrap 次数 / 该公司在本叶的周数（敏感性分析） |

在 all_* 口径下，每个叶的加权 E、d 乘以同一个系数，使总权重等于叶内不同公司的数目。Recent、Pooled、Fixed 的点估计不受这个系数影响；参数证据的似然强度受此缩放影响。该加权分段似然是固定估计构造，缩放不使同一公司的重叠周记录成为独立观测。系数保存在 `model_{year}.npz` 的 `scale` 中，`verify.py` 会核对。all_* 口径下不再生成冻结版本的中文 HTML 报告，改为输出 `results/phase/`。

`phase_report.py` 按 landmark 到下一个 4 月 30 日的月数（0–3、3–6、6–9、9–12）分层，输出公司等权和周等权的 IBS、退市与恢复 O/E、相对 B-grid 的配对差和公司级 bootstrap 区间，并列出各期限成熟样本的相位构成。

**预先指定的判断规则**（在查看结果前固定）：
1. 主口径是 `all_global`，`all_leaf` 只作敏感性分析，不根据结果在两者之间挑选。
2. 先看 `allg:Pooled` 与 B-grid 的差别：比较 6 个月和 12 个月的联合 IBS（全部年度合并、公司等权），以及 0–3、3–6 月相位的 6 个月退市和恢复 O/E。如果差距相对首次 landmark 版本明显缩小，说明取样是主要原因。
3. 在此基础上再比较 `allg:Evidence_param` 与 `allg:Pooled`、`allg:Fixed`、`V1_Evidence`。ρ 保持冻结，不重新搜索。
4. 2025 年 18 个月成熟样本单独解读，不作为主要依据。

### 已执行结果

Lemon Slurm 主运行 2906 已完成，独立核验由 2907/2908 完成，见 [相位汇总](phase_compare/phase_summary.md)、[执行结论和限制](phase_compare/execution_notes_zh.md)、[核验记录](phase_compare/independent_validation.json) 及 [作业状态](phase_compare/slurm_jobs.json)。实际 2025 年 18 个月成熟样本为 201 周、52 家公司，其中 0–3 月相位 45 周、9–12 月相位 156 周；这不是全部 8,812 个路由周的相位分布。

从本提交复跑无需再次应用补丁；从 `b9934eb` 开始时使用 [`patches/fdrsf_allweeks_step1.patch`](patches/fdrsf_allweeks_step1.patch)。补丁应用后数值实现未改动，以上文字补充说明权重与解释边界。

```bash
cd research
export FROZEN_RUN=/absolute/path/to/validation_full
export V1_ROOT="$FROZEN_RUN/private/input_v1"
mkdir -p logs
sbatch run_allweeks.slurm
```

输出目录必须不存在或为空。额外核验与 Evidence 配对比较的调用说明见 [`allweeks_checks/`](allweeks_checks/)。公开汇总不能重建相位评分所需的私有公司周记录。
