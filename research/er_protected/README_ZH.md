# 退市保护与 ER 增量实验

独立目录，基于 `89ad32ef50189f016fd35166391d7494fe5aad33`。不训练森林，不改动任何既有输入或结果。协议在 `protocol.json`。

先固定 Pooled 的退市 CIF，仅用普通候选调整恢复，叶步长上限由完整共同支持末端的概率余量决定。随后以该保护组合为起点，加入公司数折扣的 ER 恢复修正，并设同参数数量、同折扣的普通修正对照。所有步长对叶内全部时间恒定。修正为零时精确恢复基线。

另外，用既有五折 OOF 的四原始候选预测求连续单纯形权重：联合 IBS 最小且退市、恢复各自不劣于 Pooled。再在相同 OOF 上拟合受分项约束的 ER/普通残差修正。这些 OOF 最优值是训练目标，不能当作独立评价。

`n` 是提供非完全无知且未关闭证据的 OOB 近期面板去重公司数，两个面板互斥；`s=n/(n+5)` 位于 ER 归一化之后。首次应用的源权重、r、tau 都沿用上一轮已选值。未搜索新参数网格。主拟合范围为完整可观察曲线，不截断到 6 个月；所有 6/12/18/24 自然月成熟评价均输出。

## 复跑

需要 Lemon 私有冻结输入和完整上一轮缓存；公开包不包含公司记录、模型、路由、预测或评分。Python 3.13，实际依赖见 `requirements.txt`。CLARABEL 初始化后使用 SLSQP 精修，并独立验证可行性、损失和 KKT 残差；近似锥解不会被直接接受。

```bash
export PY=/home/lemon/LLMworkspace/fdrsf_er_protected_increment_v1_20261205/venv/bin/python
export PREVIOUS_RUN=/home/lemon/LLMworkspace/fdrsf_er_curve_objective_v1_20261204/run
export V1_ROOT=/home/lemon/LLMworkspace/fdrsf_parameter_evidence_full_comparison_v1_20261202/validation_full/private/input_v1
export NEW_RUN=/absolute/path/to/a_new_empty_run
bash research/er_protected/reproduce.sh all \
  --previous "$PREVIOUS_RUN" --v1-root "$V1_ROOT" --run "$NEW_RUN"
```

公开构造自检不需要私有数据：

```bash
PY=python bash research/er_protected/reproduce.sh selftest /tmp/new_selftest.json
```

Slurm 并行版本：先运行 `reproduce.sh initialize`，再对 2023/2024/2025 各运行 `sbatch --output=<新日志路径> research/er_protected/run_year.slurm <年度>`；三个成功后运行 `reproduce.sh finish`。继承上面的环境变量。程序使用排他写入，不覆盖已存在的结果。

## 输入接口与核验

从上一轮读取 `contexts/<year>_{full,fold0..4}/private/network.npz` 的 basis、曲线与共同边界，及叶表、ER 面板诊断、roles、validation_routes、冻结成员模型；从 V1 原始训练记录重算有效 OOB 证据，未以预测反推风险集。评价沿用旧 test_routes 并重新路由核对。

输出 `year_<year>/private` 留在 Lemon；`results`、`audit` 和 `compare` 可公开。`months=0` 为各周完整可观察曲线，`route_support.csv` 的 `months=-1` 是全部路由。评分先公司内周平均，再公司等权。bootstrap 只描述固定模型的公司配对差，既有验收公司仅为回顾性附表。

核验包括 Pooled 位级预测回归、保护方法退市逐点恒等、CIF 单调与三状态概率相容、固定 1/96 树权、q≤2 精确分解、独立时间积分、OOF 二次式复算、零证据不更新、收缩折半效应、原文件 SHA-256 前后不变。首次失败与重跑记录随汇总交付，任何结果不用于改选期限。
