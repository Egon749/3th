# FD-RSF 完整曲线ER验证公开复跑包

中文报告：research/er_curve_compare/execution_notes_zh.md
固定数学规则与依赖：research/er_curve/README_ZH.md、protocol.json、requirements.txt

解压后在包根目录独立复跑构造自检：

```bash
PY=python3 bash research/er_curve/reproduce.sh selftest --output /new/path/selftest.json
```

完整实证需要授权的Lemon私有输入与上一轮隔离森林；接口与Slurm入口见README。包中没有公司清单、风险集、模型、路由、逐周评分或私有预测，不能由公开汇总恢复这些数据。

模型预测完整支持曲线，6个月只是预定早期校准检查点。全部预定期限和不利结果均保留。r不是正确率，证据质量不是统计置信区间；历史数据的公司隔离不等于全开发流程从未暴露的前瞻验证。

ZIP实际解包、哈希核对和入口自检结果见bundle_verification.json。
