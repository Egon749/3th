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

## 第 2 步：叶层面证据、时期偏移校正、日历季节

第 1 步发现两个问题。第一，逐区间计算的相容度几乎全部停在 ρ（a 低于 ρ/2 的区间不到 1.2%），所以 Evidence 实际约等于 Fixed；而只用近期数据的 Recent 在 12–24 个月最好，说明新旧来源确实不相容。第二，所有方法（包括 B-grid）的恢复预测都没有季节性：6 个月恢复 O/E 在 6–9 相位只有 0.05。第 2 步在 all_global 全周口径上分别改一个因素，三次运行互不叠加：

| 运行 | 参数 | 改动 | 不变 |
|---|---|---|---|
| `step2_leaf` | `--evidence leaf` | 每个叶只估一个 a，用叶内全部支持区间的似然：a = expit(logit ρ + Σ_h u_h)，各区间仍是 λ_h(a)=(dn_h+a·do_h)/(En_h+a·Eo_h) | Recent、Pooled、Fixed 与 all_global 运行逐位相同 |
| `step2_shift` | `--evidence shift_leaf` | 先用全部叶和区间估计近期/旧期风险比（退市、恢复各一个，Poisson 共同比值 MLE），旧来源暴露除以该比值后再借用；Pooled、Fixed 也借用校正后的旧数据；Evidence 为叶层面 | Recent 逐位相同 |
| `step2_season` | `--season calendar` | 风险率 = 叶内各区间水平 × 全局日历月因子 s_k(c)；s_k 由训练周（公司权重 1/n_i）按"区间 × 日历月"Poisson 模型交替精确更新估计，按暴露加权均值为 1 归一，下限固定为 1%；四种方法都用季节有效暴露；Evidence 为逐区间（因子按原因不同，求解器推广为分原因暴露，仍枚举 H″ 分子多项式的全部实根） | 树、取样、ρ、评分口径 |

预测时按 landmark 所在月份（0=1 月 … 11=12 月）选用对应的季节因子；季节模型的成员文件多一个 `season` 数组。风险比和季节因子都只用部署年 1 月 1 日以前的训练标签。

```bash
cd research
export V1_ROOT=/absolute/path/to/validation_full/private/input_v1
export ALLG_RUN=/absolute/path/to/allweeks_all_global
mkdir -p logs
j1=$(sbatch --parsable -J s2_leaf   run_step2.slurm leaf)
j2=$(sbatch --parsable -J s2_shift  run_step2.slurm shift)
j3=$(sbatch --parsable -J s2_season run_step2.slurm season)
sbatch -J s2_compare --dependency=afterok:$j1:$j2:$j3 run_step2.slurm compare
```

`compare` 作业依次运行：`solver_selftest.py`（不需私有数据，核对新求解器与冻结求解器一致、稠密扫描、风险比与季节因子能还原已知值）、`regression_check.py`（用当前代码重拟合 2024 年的 first 与 all_global 并与冻结运行、第 1 步运行逐项比对；比对第 2 步中不应改变的方法的逐周评分）、`phase_report.py`。前两步任一失败即停止。

`step2_compare/phase_summary.md` 开头是预先指定的配对比较，完整数字在 `phase_compare_pairs.csv`；叶层面 a 的分布在各运行的 `results/effective_coefficient_leaf_summary.csv`，风险比和季节因子在 `audit/fit_{year}.json`。

**预先指定的判断规则**（看结果前固定；ρ、季节下限 1%、每原因一个风险比都不再调整）：

1. **主检验（叶层面证据）**，全部年度合并、公司等权、联合 IBS：
   - A1：在 6、12、18 个月，`leaf:Evidence_param` 都不显著差于 `allg:Recent` 和 `allg:Pooled` 中当期联合 IBS 点估计较低的那个，即配对差（Evidence − 该方法）的 95% 区间下限 ≤ 0。
   - A2：在 12、18 个月，`leaf:Evidence_param` 显著好于 `allg:Pooled`（配对差区间上限 < 0）。
   - A1 和 A2 同时满足，才写"按相容度自动调整借用有效"。否则如实报告哪一条没有满足。
2. **次要检验（时期偏移）**：`shift:Pooled − allg:Pooled` 说明一个全局风险比能否吸收系统偏移；`shift:Evidence_param` 对 `allg:Recent` 和 `leaf:Evidence_param` 的差说明校正后旧数据是否重新有用。无论结果如何都报告，不用来替代主检验。
3. **季节**：主指标是 `season:Pooled − allg:Pooled` 的 6 个月联合 IBS（区间上限 < 0 为改善）；同时报告 6 个月恢复 O/E 在 6–9、9–12 相位的变化，以及 Recent、Evidence 的同样对比。
4. 24 个月只有 2023、2024 年，2025 年 18 个月样本几乎全在戴帽初期，二者都单独解读，不作为主要依据。

## 第 3 步：精确日历季节、借用与季节组合、退市类型

第 2 步的季节模块按“landmark 当月 15 日 + 区间中点”把事件归到月份，误差可达约 ±30 天。结果是 5 月集中发生的事件被抹到 3、4 月；同时同一条季节曲线被套在了全年都可能发生的交易类退市上（12 月、1 月退市因子落到 1% 下限）。第 3 步把这两点分开处理，并把有效的改动组合起来。所有运行都基于 all_global 全周口径。

**精确日历季节（`--season exact`）**：日历因子定义在 24 个半月（每月 1–15 日、16 日至月末）上。训练周的暴露按实际日历日精确积分，用“区间 × 半月”的 Poisson 模型交替精确更新估计；预测时按 landmark 的日历日（一年中的第几天）取各 30 日区间内日历因子的精确平均，因此每个区间端点上的累积风险是精确的。季节因子下限仍为 1%。`--season-causes` 决定哪些原因有季节：

| 取值 | 退市 | 恢复 |
|---|---|---|
| `both` | 季节 | 季节 |
| `recovery` | 常数 | 季节 |
| `recovery_mix` | (1−w) + w·季节曲线；w 用部署年前 3 年内 landmark 的训练周、按剖面似然估计 | 季节 |
| `typed` | 财务、规范等退市：季节；交易类退市：常数（内部三个原因，预测时相加） | 季节 |

`typed` 需要 `--delisting-types`：一个 CSV，列为 `code,delisting_type`，每家公司一行；`trading` 表示交易类强制退市（面值、市值、成交量、股东人数等），其他任何取值都按非交易类处理，未列出的退市公司也按非交易类处理并计数。shift_leaf 与季节组合时，每个内部原因各估一个近期/旧期风险比；某原因在一侧没有事件时风险比取 1。

| 运行 | 参数 | 回答的问题 |
|---|---|---|
| `step3_exact_both` | `--season exact --season-causes both` | 精确日历本身（对照第 2 步 `step2_season`） |
| `step3_exact_recovery` | `… --season-causes recovery` | 只给恢复加季节 |
| `step3_exact_mix` | `… --season-causes recovery_mix` | 退市取季节与常数的混合 |
| `step3_shift_exact_mix` | 上一行 + `--evidence shift_leaf` | 时期偏移校正 + 叶层面证据 + 季节 |
| `step3_shift_exact_recovery` | `exact_recovery` + `--evidence shift_leaf` | 同上，退市不带季节 |
| `step3_typed` | `… --season-causes typed --delisting-types FILE` | 退市分类型（有类型数据时） |
| `step3_shift_typed` | 上一行 + `--evidence shift_leaf` | 分类型 + 偏移校正 + 证据 |

```bash
cd research
export FROZEN_RUN=/absolute/path/to/validation_full V1_ROOT=/absolute/path/to/validation_full/private/input_v1
export ALLG_RUN=/absolute/path/to/allweeks_all_global
export DELISTING_TYPES=/absolute/path/to/delisting_types.csv   # 没有类型数据时不设，并跳过 typed 两组
mkdir -p logs;ids=();V="exact_both exact_recovery exact_mix shift_exact_mix shift_exact_recovery"
[ -n "${DELISTING_TYPES:-}" ] && V="$V typed shift_typed"
for v in $V; do ids+=($(sbatch --parsable -J s3_$v run_step3.slurm $v)); done
sbatch -J s3_compare --dependency=afterok:$(IFS=:;echo "${ids[*]}") run_step3.slurm compare
```

季节运行按 landmark 的日历日逐日计算预测，评分比之前慢，每组约 20–60 分钟。`compare` 作业先跑 `solver_selftest.py`（新增三原因求解、精确日历估计与暴露、混合权重的自检）和 `regression_check.py`（用当前代码重拟合 2024 年的冻结、all_global 与第 2 步三组运行并逐项比对；核对第 2、3 步各运行中不应改变的方法的逐周评分），再输出两种评价口径：

- `step3_compare_all/`：2023–2025 年合并（与前两步相同的口径）；
- `step3_compare_2024on/`：只含 2024、2025 年。

两份 `phase_summary.md` 开头都是固定的配对比较表，回答上表各行的问题；完整数字在 `phase_compare_pairs.csv`，各运行的季节曲线、混合权重、风险比和类型计数在 `audit/fit_{year}.json`。
