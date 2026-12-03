# FD-RSF 参数证据：固定森林完整预测比较

2026-12-02 冻结版本。包含 2023、2024、2025 三个部署年度的 9 个固定 B 森林及四种叶估计的 **36 个成员模型**，每年按 3 个种子 × 32 棵树等权组合。

四种方法为 `Recent`、`Pooled`、`Fixed`、`Evidence_param`。树结构和输入保持冻结，只重新估计叶内曲线。

2026-12-03 已完成第 1 步全周取样对照：见 [相位汇总 phase_summary.md](research/phase_compare/phase_summary.md)、[中文执行结论](research/phase_compare/execution_notes_zh.md) 和 [独立核验记录](research/phase_compare/independent_validation.json)。主口径 `all_global` 的 Pooled 相对 B-grid，6/12 个自然月联合 IBS 相对差分别为 −1.50% / +0.68%；首次 landmark 版本为 +17.50% / +22.79%。全周参数证据相对 Pooled、Fixed 在 6/12/18 个月未显示稳定增益。

以下 `models/` 和原报告仍对应首次 landmark 冻结版；新增全周模型及公司级评分保存在 Lemon 独立运行目录，公开汇总位于 [`research/allweeks_results/`](research/allweeks_results/)。

## 结果

**参数证据没有显示稳定的整体预测优势。** 18 个自然月联合 IBS 的主比较（Evidence_param − Fixed，负值表示改善）：

| 年度 | 差值 |
|---|---:|
| 2023 | −0.001956 |
| 2024 | −0.009314 |
| 2025 | +0.007966 |
| 公司等权汇总 | −0.000567 |

汇总描述性配对 95% 区间为 [−0.005193, 0.003957]。2023、2024 年仍未胜过 Recent。详见 [中文报告](docs/report_zh.html)、[主结果 CSV](docs/main_18_months.csv) 和 [配对差值](research/results/paired_differences.csv)。下载 HTML 后可直接打开。

## 加载模型并预测

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python inference.py --input examples/synthetic_inputs.npy --output predictions_demo.npz --year 2024 --method Evidence_param --times 0 30 180 365 548 730
```

示例是全零、全缺失和全一的构造输入，仅用于跑通接口，不代表真实企业。

```python
import numpy as np
from inference import predict

X = np.load("prepared_B_features.npy", allow_pickle=False)  # n × 79
P = predict(X, year=2024, method="Evidence_param", times=[30, 365, 548, 730])
# P.shape == (n, 4, 3)，最后一轴为 S、F_D、F_R。
```

输入必须已经按原协议构造，并严格按 [79 列特征顺序](models/feature_order.json) 排列，缺失值使用 NaN。`source_feature_id` 是原始字典编号，**不是输入矩阵列号**；矩阵使用 `column`。本仓库不自动从原始公告或行情重建特征，也不提供私人训练记录。

风险率时间单位是日。自然月应按每条 landmark 的日历计算，548 天只是本例的查询时点。预测使用区间内连续指数 CIF，近期支持末端之后按冻结 B-grid 条件增量续接；Recent 的含义是“近期估计＋共同参考续接”。不能把 30 日采样数组当成阶梯函数积分。

## 内容与复算

- [`models/`](models/)：36 个可推理的成员 NPZ，保存叶区域、切点、缺失路由、风险率、支持末端与参考续接；不含公司标识、训练成员或评价路由。
- [`inference.py`](inference.py)：从输入直接计算固定叶路由并按原两级权重平均，无须私有路由表。
- [`research/`](research/)：原研究代码、冻结配置、无企业标识的叶级充分统计、汇总结果与核验记录。
- [`models/manifest.json`](models/manifest.json)：模型文件 SHA-256、年份、种子与组合权重。
- [`tests/`](tests/)：公开构造输入的接口、概率约束与缺失路由测试。

```bash
# 从公开叶充分统计重算参数/CIF，并重算已保存 bootstrap 汇总的配对区间。
python research/run_comparison.py --mode light --output replay_light

# 完整风险集和评分复跑，需要用户授权的原 V1 私有目录。
python research/run_comparison.py --mode full --v1-root /path/to/fdrsf_reliability_rho_v1_20261202 --output replay_full --workers 3
```

原研究已在 Lemon Slurm 完整运行并复跑：56 份 CSV 逐字节一致、612 个 NPZ 数组相同。连续求解与用户提供的原实现对全部 62,615 个有效区间核对；精确二阶重构最大误差约 2.55×10⁻¹⁵。推理发布副本另与全部 8,812 个评价输入的原固定路由及预测核对，记录见 `docs/inference_verification.json`。

公司级数据和完整评分记录继续保留在授权私有环境。已有年度已在前期研究中查看，本版本是回顾性方法比较；冻结 rho 不是新表示下重新调优的参数。
