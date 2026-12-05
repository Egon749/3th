# 公开交付包

先读 `research/er_protected_compare/summary_zh.md`，详细表在同目录。`execution_incidents.json` 和 `logs/` 保留失败与重跑记录。`audit/` 给出核验和哈希。

本包不含公司级资料、任何森林或成员模型、叶预测数组、路由和逐周评分。真实复算须在有授权私有缓存的 Lemon 上运行。缺少私有缓存时，不能靠公开汇总重建实证风险集。

安装 `research/er_protected/requirements.txt`；实际运行使用项目独立 venv。全部复跑入口（包含简洁中文结论生成；目标目录必须全新）：

```bash
export PY=/home/lemon/LLMworkspace/fdrsf_er_protected_increment_v1_20261205/venv/bin/python
bash research/er_protected_delivery/reproduce.sh \
 --run /absolute/path/to/a_new_empty_run \
 --previous /home/lemon/LLMworkspace/fdrsf_er_curve_objective_v1_20261204/run \
 --v1-root /home/lemon/LLMworkspace/fdrsf_parameter_evidence_full_comparison_v1_20261202/validation_full/private/input_v1
```

仅运行公开构造检查：

```bash
PY=python bash research/er_protected_delivery/reproduce.sh selftest /tmp/new_selftest.json
```

独立汇总复算：`python research/er_protected_delivery/summarize.py --compare research/er_protected_compare`。上述三年真实执行、完整核验已在 Lemon 完成。交付前还从实际 ZIP 解压运行了公开自检，结果单独记录；公开包自身不能独立验证未公开的公司数据。

`bundle_manifest.json` 逐文件列出 SHA-256。依赖包含原冻结代码的只读副本，用于导入评分与精确分解；没有在包中重训或调用旧的训练入口。`months=0` 与自然月分开，旧验收公司不重新充当独立验证。
