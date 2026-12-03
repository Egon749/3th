# 全周对照的额外核验

`run_allweeks.slurm` 是主入口；本目录保存实际执行的补充核验与报告生成代码。主分析为 `all_global`，`all_leaf` 仅作敏感性分析。所有输入和阈值在本次结果比较前固定。

- `validate_allweeks.py`：与用户附件连续求解器核对；从冻结训练公司周、bootstrap 和叶路由独立重算取样、权重、暴露与事件质量；检查三个基准评分完全不变、相位总评分可复现及 67 份冻结输入哈希未改变。
- `compare_readouts.py`：使用相同的公司内平均、相位定义和固定 bootstrap，补充 Evidence_param 相对 Pooled、Fixed、V1_Evidence 的差值。
- `build_delivery.py`：从已验证的汇总文件生成本次中文执行说明；这是本次固定实验的报告模板，含本次作业编号与结论。

## 完整复核

需要获授权的冻结私有输入和 `validation_full/private/scores_*.parquet`。公开表格不能替代公司周风险集或评分。Python 依赖与 `research/requirements.txt` 相同；报告使用 `tabulate` 时生成 Markdown 表，否则退回纯文本表。

以下结构对应实际运行目录：

```text
wrapper/
  audit/input_snapshot.json
  repo/research/
    code/
    input/FD_RSF_Parameter_Continuous_Readout_20261202.zip
    allweeks_all_global/
    allweeks_all_leaf/
    phase_compare/
```

把仓库检出到 `wrapper/repo`，先按 `research/README_ZH.md` 运行主入口，再复制已提供的 `research/phase_compare/input_snapshot.json` 到 `wrapper/audit/input_snapshot.json`。如冻结输入移动了位置，只修改快照的 `frozen_run` 为实际路径，保留文件列表与全部 SHA-256。

```bash
python -B wrapper/repo/research/allweeks_checks/validate_allweeks.py --root wrapper
python -B wrapper/repo/research/allweeks_checks/compare_readouts.py \
  --root wrapper --frozen-run /absolute/path/to/validation_full
python -B wrapper/repo/research/allweeks_checks/build_delivery.py --root wrapper
```

新复跑不要复制本次 `oracle_completed_all_global.json` 恢复凭据到 `wrapper/audit`：它只对应作业 2907 已完成的特定模型和 CSV。正常复跑会重新运行两种口径的全部连续求解器比对。实际核验日志保存于 `phase_compare/run_records/`，其中 2907 在完成数值比对后因审计附件路径缺失而退出，2908 核对结果哈希后继续完成；失败记录保留。

公开结果在 `allweeks_results/`，公司级中间数据和全周成员模型留在 Lemon 各自运行目录。本次未改变根目录 `models/` 的首次 landmark 冻结模型。
