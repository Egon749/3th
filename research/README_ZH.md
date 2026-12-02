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
