# FD-RSF：独立重训与完整曲线保护混合

本实验测试在保持 q≤2 和竞争风险相容的条件下，能否通过包含 Pooled 的完整曲线读出取得改进。重新训练的是单独目录中的 B 森林，原模型和产物不变。训练树形允许随独立训练子集改变；四个比较方法在每个年度共享这批新树。

## 冻结设计

- 年度2023/2024/2025，种子17/43/101，每成员32树。原深度、分裂评分、79输入、bootstrap规则和叶支持约束均继承。
- 公司来源仍按首次入组年度分旧源和最近三年。近期公司通过固定散列的五桶分为3桶建模、1桶选γ、1桶验收；旧源公司全部建模。实际比例受公司数影响，不重分组寻找结果。
- 切点、树分裂、bootstrap、AJ、ER及乘积参考Q只接触建模公司。ER内部仍采用上一版六组OOB角色和相合质量、ER合成、对称读出；不再调整这些公式。
- 训练用数据仅取部署前修订后的annual_time/annual_event，不加载未截断的未来结局字段。评价数据在γ与验收决定写出后才加载。
- 混合在叶内完整S/D/R曲线上进行：Pγ=(1−γ)Pooled+γ ER。同一年度一个γ用于所有叶、原因和时间；森林外层等权。不能把本实现换成风险率或条件转移混合后仍沿用同一二次损失证明。
- 主校准目标为近期公司部署前可观察、模型有支持的完整曲线联合IBS：逐周积分除以该周可观察宽度，先公司内平均，再公司等权。每周终点=min(部署前日历随访，训练森林共同支持末端)。这是变长支持目标，不是固定18个月总体IBS。
- L(γ)=L(0)+2Bγ+Aγ²，γ=clip(−B/A,0,1)，A=0时γ=0。只学习这个系数，没有额外搜索。
- 单独验收集上使用Z=(IBS_mix−IBS_Pooled)/2∈[−1,1]，上界mean(Z)+sqrt(2log(1/α)/n)，α=0.05/3。上界≤0才采用混合，否则保留Pooled；γ=0直接由模型恒等性确认。
- 不在验收后重新拟合模型。报告Pooled_AJ、ER_symmetric、Tuned_mix、Guarded_mix四个固定输出。6/12/18/24自然月评分和逐状态O/E均报告；不以其成绩修改γ。

风险界需要验证公司独立且与所定义目标总体同分布，候选模型与验收标签独立。公司划分验证的是数据流隔离，不证明金融公司的统计独立。历史资料曾被用于前期开发，本轮属于回顾性管线验证，不能声称整个开发过程获得了新的独立95%前瞻保证。

## 运行

在仓库根目录配置已有授权输入，指定不存在的新输出目录：

```bash
export V1_ROOT=/absolute/path/to/validation_full/private/input_v1
export PREVIOUS_SYMMETRIC=/absolute/path/to/fdrsf_er_symmetric_readout_v1_20261204/run
bash research/er_safe/reproduce.sh --run /absolute/path/to/NEW_run
```

入口先自检并保存旧产物哈希，再提交三个Slurm年度作业和一个依赖汇总作业。所有输出只写到NEW_run及新仓库的logs。调度脚本默认compute分区的lemon节点；PY可指定Python环境。完整实证约需原始私有输入及此前保护清单所列目录，公共包不能重建公司风险集。

单年入口（本轮实际使用的Slurm任务调用）：

```bash
python -B research/er_safe/run.py fit --v1-root "$V1_ROOT" --year 2024 --output /absolute/path/to/NEW_year_2024
```

三个年度已通过而尚未提交汇总时，可验证拟合代码哈希后执行：

```bash
bash research/er_safe/reproduce.sh --run /absolute/path/to/existing_run --finish-existing
```

该操作只提交尚未运行的独立审计和汇总，不覆盖年度结果。禁止在断言失败后修改阈值或用此入口跳过失败年度。

公共包构造自检无需私有数据：

```bash
python -B research/er_safe/run.py selftest --output /absolute/path/to/NEW_selftest.json
```

环境：Python 3.13；numpy、pandas、scipy、pyarrow、matplotlib。原始实现和版本记录见source_provenance.json及汇总audit/environment.json。无需tabulate。

## 核验与公开边界

独立审计重新计算训练子集、公司排除、切点与bootstrap；用事件时间和网格交点直接积分，另行推导A、B、γ及验收决定；核对概率和、单调、完整曲线混合恒等式、模型重载与精确二阶分解。旧目录前后SHA-256必须相同。

公开目录仅含代码、汇总CSV/JSON/MD/PNG、日志和核验。公司角色清单、任何成员模型、预测及逐周评分只留Lemon/private。执行报告见../er_safe_compare/execution_notes_zh.md。
