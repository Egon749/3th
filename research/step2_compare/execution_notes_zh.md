# FD-RSF 第 2 步：固定三个对照的执行结果

基线提交 `0b80ecd58fbd6972fec91c27518b2e15fdc44388`；补丁 SHA-256 `2cc2099800e2311a2a05b4700ae94f61689cb4214697ddb9fa199ad9bb45904a`。原补丁通过哈希核对和 `git apply --check`，数值代码与预先写好的判断规则均未修改。

## 1. 主检验

**A1 与 A2 未同时满足；按预定规则不能写“按相容度自动调整借用有效”。** A1：未满足；A2：满足。只按 README 第 2 步的规则判定，不用次要、季节、分年度或 24 个月结果替代主检验。

以下均为全部年度、全部相位、公司等权联合 IBS。差 = 前者 − 后者，负值较好；relative_pct 是相对参照 IBS 的百分比。区间为固定模型、公司重采样 1,000 次的配对 95% 区间，种子 20261202。

```
 months                              pair  difference  relative_pct    CI_low   CI_high  companies
      6 leaf:Evidence_param − allg:Recent   -0.001579     -0.430119 -0.002830 -0.000312        134
      6 leaf:Evidence_param − allg:Pooled    0.001179      0.323563 -0.001793  0.004491        134
     12 leaf:Evidence_param − allg:Recent    0.005093      1.153097  0.002642  0.007495        134
     12 leaf:Evidence_param − allg:Pooled   -0.011077     -2.419505 -0.016945 -0.004396        134
     18 leaf:Evidence_param − allg:Recent    0.009808      2.008929  0.006740  0.012813        133
     18 leaf:Evidence_param − allg:Pooled   -0.018226     -3.530536 -0.026605 -0.009514        133
```

A1 逐期限选用 Recent 与 Pooled 中联合 IBS 点估计较低的参照，检验区间下限 ≤ 0：

```
 months lower_IBS_reference  reference_IBS  difference    CI_low  CI_high  passed
      6         allg:Pooled       0.364385    0.001179 -0.001793 0.004491    True
     12         allg:Recent       0.441647    0.005093  0.002642 0.007495   False
     18         allg:Recent       0.488198    0.009808  0.006740 0.012813   False
```

A2 检验 12、18 个月相对 Pooled 的区间上限 < 0：

```
 months  difference    CI_low   CI_high  passed
     12   -0.011077 -0.016945 -0.004396    True
     18   -0.018226 -0.026605 -0.009514    True
```

## 2. 叶层面 a 与时期风险比

a 是本次固定叶似然下的有效借用系数，ρ 保持冻结；两者不解释为来源“正确的百分比”。fraction 列是叶比例，未用评价结局重新选择 a 或 ρ。沿用核验代码的数值口径：fraction_a_zero 指 a < 1e−12，fraction_at_rho 指 |a−ρ| < 1e−10。2025 年 leaf 的 a 中位数为 1.34255e−9，表内六位小数显示为 0，不代表精确为零。

```
  run  year  leaves  rho_old   mean_a  median_a  p10      p90  fraction_a_zero  fraction_a_below_0_1  fraction_a_below_half_rho  fraction_at_rho
 leaf  2023     828 0.900000 0.673200  0.844635    0 0.896328         0.155797              0.184783                   0.201691         0.015700
 leaf  2024     861 0.900000 0.580943  0.827977    0 0.896198         0.225319              0.299652                   0.312427         0.011614
 leaf  2025     892 0.800000 0.290472  0.000000    0 0.790283         0.487668              0.587444                   0.608744         0.001121
shift  2023     828 0.900000 0.683204  0.844966    0 0.896688         0.159420              0.179952                   0.189614         0.015700
shift  2024     861 0.900000 0.620712  0.837314    0 0.896338         0.217189              0.257840                   0.267131         0.011614
shift  2025     892 0.800000 0.355465  0.091577    0 0.792355         0.440583              0.500000                   0.517937         0.001121
```

shift 每个部署年仅从训练期资料估计退市、恢复各一个近期/旧期风险比，原旧期暴露除以该比值：

```
 year  delisting  recovery
 2023   1.929229  0.832272
 2024   1.921032  0.679411
 2025   3.144061  0.571397
```

## 3. 次要检验：时期偏移

以下三项均按预先指定的期限和参照报告，不改变主结论。

```
 months                                       pair  difference  relative_pct    CI_low   CI_high  companies
      6                 shift:Pooled − allg:Pooled   -0.000224     -0.061430 -0.003906  0.003564        134
      6         shift:Evidence_param − allg:Recent   -0.001721     -0.468829 -0.002663 -0.000840        134
      6 shift:Evidence_param − leaf:Evidence_param   -0.000142     -0.038877 -0.001184  0.000895        134
     12                 shift:Pooled − allg:Pooled   -0.013836     -3.022106 -0.021238 -0.005733        134
     12         shift:Evidence_param − allg:Recent    0.000755      0.170863 -0.000453  0.001954        134
     12 shift:Evidence_param − leaf:Evidence_param   -0.004338     -0.971037 -0.006208 -0.002230        134
     18                 shift:Pooled − allg:Pooled   -0.024109     -4.670129 -0.035031 -0.013195        133
     18         shift:Evidence_param − allg:Recent    0.000877      0.179658 -0.001184  0.002980        133
     18 shift:Evidence_param − leaf:Evidence_param   -0.008930     -1.793246 -0.011667 -0.005857        133
```

## 4. 季节

主指标 `season:Pooled − allg:Pooled` 的 6 个月联合 IBS 差为 -0.011937，95% 区间 [-0.023494, 0.000975]；按区间上限 < 0 的规则，未满足改善条件。Pooled 的 12、18 个月及 Recent、Evidence 的同类对比一并保留：

```
 months                                        pair  difference  relative_pct    CI_low   CI_high  companies
      6                 season:Pooled − allg:Pooled   -0.011937     -3.275901 -0.023494  0.000975        134
      6                 season:Recent − allg:Recent   -0.014696     -4.002690 -0.025305 -0.002430        134
      6 season:Evidence_param − allg:Evidence_param   -0.012193     -3.342542 -0.023692  0.000886        134
     12                 season:Pooled − allg:Pooled   -0.014156     -3.092072 -0.026724 -0.002926        134
     12                 season:Recent − allg:Recent   -0.012046     -2.727533 -0.024377 -0.000381        134
     12 season:Evidence_param − allg:Evidence_param   -0.014582     -3.191449 -0.027164 -0.003000        134
     18                 season:Pooled − allg:Pooled    0.003724      0.721301 -0.004111  0.011495        133
     18                 season:Recent − allg:Recent    0.015866      3.249885  0.006346  0.025801        133
     18 season:Evidence_param − allg:Evidence_param    0.006187      1.200924 -0.001943  0.014347        133
```

6 个月恢复 O/E 的指定相位对比（O/E = 公司等权观测概率 / 公司等权预测概率）：

```
phase                method  observed_company  predicted_company  O_over_E_company  companies  weeks
  6-9           allg:Recent          0.012789           0.172284          0.074233        125   1872
  6-9           allg:Pooled          0.012789           0.249265          0.051308        125   1872
  6-9   allg:Evidence_param          0.012789           0.242084          0.052829        125   1872
  6-9         season:Recent          0.012789           0.086193          0.148378        125   1872
  6-9         season:Pooled          0.012789           0.120948          0.105741        125   1872
  6-9 season:Evidence_param          0.012789           0.116793          0.109503        125   1872
 9-12           allg:Recent          0.094476           0.174654          0.540929        134   2322
 9-12           allg:Pooled          0.094476           0.246880          0.382678        134   2322
 9-12   allg:Evidence_param          0.094476           0.240431          0.392942        134   2322
 9-12         season:Recent          0.094476           0.097589          0.968097        134   2322
 9-12         season:Pooled          0.094476           0.139618          0.676672        134   2322
 9-12 season:Evidence_param          0.094476           0.136007          0.694639        134   2322
```

各年两种原因的 12 个日历月因子；按原补丁归一后施加 1% 下限，未更改下限：

```
 year  calendar_month  delisting_factor  recovery_factor
 2023               1          0.010000         0.120399
 2023               2          0.532769         0.818630
 2023               3          1.052058         2.487629
 2023               4          2.385522         4.094146
 2023               5          7.312298         3.422274
 2023               6          1.005595         0.853393
 2023               7          0.193135         0.372235
 2023               8          0.663651         0.224867
 2023               9          0.201034         0.154093
 2023              10          0.645465         0.140157
 2023              11          0.050591         0.150149
 2023              12          0.010000         0.160490
 2024               1          0.010000         0.106851
 2024               2          0.385641         0.761427
 2024               3          0.858684         2.377356
 2024               4          1.509122         3.732483
 2024               5          6.050846         3.222097
 2024               6          2.565491         1.057833
 2024               7          1.214867         0.486733
 2024               8          0.761195         0.299875
 2024               9          0.133388         0.163658
 2024              10          0.433094         0.166098
 2024              11          0.034210         0.147827
 2024              12          0.010000         0.145625
 2025               1          0.010000         0.098100
 2025               2          0.437783         0.693920
 2025               3          0.863760         2.159700
 2025               4          1.001749         3.264028
 2025               5          4.284441         3.006558
 2025               6          2.732804         1.544362
 2025               7          2.585067         0.622591
 2025               8          0.983177         0.360306
 2025               9          0.274289         0.218165
 2025              10          0.295723         0.201006
 2025              11          0.022926         0.143302
 2025              12          0.010000         0.136580
```

季节映射采用补丁固定的 landmark 月份及 30 日区间中点近似，不是逐条记录按精确日历日重新切分。季节模型的 q≤2 分解核验分别固定 12 个 landmark 月份；不据此新增对“把月份也作为一个输入后”的总体交互阶数主张。

## 5. 成熟样本与附表

```
 months  companies  weeks
      6        134   7968
     12        134   6428
     18        133   4513
     24         81   3248
```

24 个月仅覆盖 2023、2024 年；2025 年无成熟 24 个月评分。以下 24 个月结果作为单独补充，不参与 A1/A2：

```
 months                                        pair  difference  relative_pct    CI_low   CI_high  companies
     24           leaf:Evidence_param − allg:Recent    0.011073      1.940149  0.006726  0.014929         81
     24           leaf:Evidence_param − allg:Pooled   -0.024023     -3.965181 -0.033441 -0.015005         81
     24                  shift:Pooled − allg:Pooled   -0.036286     -5.989224 -0.050551 -0.022057         81
     24          shift:Evidence_param − allg:Recent   -0.001803     -0.315930 -0.005489  0.001845         81
     24  shift:Evidence_param − leaf:Evidence_param   -0.012877     -2.213141 -0.017872 -0.007801         81
     24                 season:Pooled − allg:Pooled   -0.003514     -0.579986 -0.010877  0.004910         81
     24                 season:Recent − allg:Recent   -0.002381     -0.417189 -0.009723  0.006106         81
     24 season:Evidence_param − allg:Evidence_param   -0.003627     -0.602204 -0.010957  0.004892         81
```

2025 年 18 个月只有 201 个成熟公司周、52 家公司；其中 0–3 相位 45 周、9–12 相位 156 周，另两相位为零。相位是到下一年报截止日 4 月 30 日的天数/30.4375，不能直接称为公司“戴帽初期”；评分期限仍按自然月。其结果单列，不用来替代全部年度的预定判定：

```
 months                                        pair  difference  relative_pct    CI_low   CI_high  companies
     18           leaf:Evidence_param − allg:Recent    0.013018      3.882862  0.009360  0.017007         52
     18           leaf:Evidence_param − allg:Pooled   -0.017952     -4.901666 -0.034199 -0.002393         52
     18                  shift:Pooled − allg:Pooled   -0.021975     -6.000064 -0.041172 -0.004598         52
     18          shift:Evidence_param − allg:Recent    0.002897      0.864173  0.000099  0.005691         52
     18  shift:Evidence_param − leaf:Evidence_param   -0.010121     -2.905859 -0.012404 -0.007928         52
     18                 season:Pooled − allg:Pooled    0.011083      3.026010  0.001420  0.020215         52
     18                 season:Recent − allg:Recent    0.044358     13.230448  0.028764  0.059338         52
     18 season:Evidence_param − allg:Evidence_param    0.017632      4.787126  0.006787  0.027979         52
```

完整分年度附表：[annual_joint_pairs.csv](annual_joint_pairs.csv)。其余分项、相位和周等权结果见原始相位汇总文件。

## 6. 核验、作业及保留范围

solver_selftest 与 regression_check 均为 passed；后者用当前代码重拟合 2024 年 first/all_global，并逐项复现冻结叶产品；指定的 39 份逐周方法—年度评分完全相同。三组 verification、score_summary_checks、full_entrypoint 均通过，目标优势均 ≥ −1e−9。

| variant   | status   |   min_objective_advantage |   max_reconstruction_error |   max_probability_sum_error |   min_probability |   min_CIF_increment |   q_max |
|:----------|:---------|--------------------------:|---------------------------:|----------------------------:|------------------:|--------------------:|--------:|
| leaf      | passed   |             -4.440892e-16 |               2.220446e-15 |                1.110223e-15 |     -1.354472e-14 |       -1.110223e-16 |       2 |
| shift     | passed   |              0.000000e+00 |               2.775558e-15 |                1.110223e-15 |     -1.354472e-14 |       -1.110223e-16 |       2 |
| season    | passed   |             -6.418477e-16 |               3.108624e-15 |                4.218847e-15 |     -4.118927e-14 |       -1.110223e-16 |       2 |

未对三个新运行使用 oracle_check.py。新求解器依靠补丁的 selftest、稠密扫描及 analyze 固定子集重解核对。未训练森林、未搜索 ρ、未新增方法或取样口径。

67 份冻结输入在前后两次哈希检查均一致，全部 677 个受保护文件未改变。原 audit/input_manifest.json 实际列出 45 份 V1 输入；其余 21 份冻结逐周评分和 1 份 protocol 使用第 1 步保存的 67 文件快照核对。两份清单的 45 份交集逐项一致。

作业均使用原脚本的 3 CPU、16 GB、24 小时时限。无实验作业失败、无重跑、无实验规则偏离；排队不计入实际运行时间。开始和结束时间按 America/New_York 展示，原 UTC 时间保留在作业 JSON。附件起初未出现在 Library 文件检索中，随后按本次附件原始 ID 成功取回并核对哈希，此过程未运行模型。

```
variant job_id     state exit_code  runtime            start_New_York              end_New_York
   leaf   2910 COMPLETED       0:0 00:01:59 2026-12-03T04:14:55-05:00 2026-12-03T04:16:54-05:00
  shift   2911 COMPLETED       0:0 00:01:59 2026-12-03T04:16:54-05:00 2026-12-03T04:18:53-05:00
 season   2912 COMPLETED       0:0 00:05:02 2026-12-03T04:18:53-05:00 2026-12-03T04:23:55-05:00
compare   2913 COMPLETED       0:0 00:03:05 2026-12-03T04:23:55-05:00 2026-12-03T04:27:00-05:00
```

发布前新增的 Git 格式检查返回退出码 2：原补丁及自动生成的 phase_summary.md 含尾随空格，报告末尾有空行。为保持原补丁哈希和运行产物原字节，未清理这些文件；完整检查输出见 run_records/publication_whitespace_check.txt。这是额外的格式检查记录，不是预定实验断言失败；所有预定实验核验原样通过。

公司明细、成员模型、预测、逐周评分及回归检查的子目录仅留 Lemon。GitHub 只发布代码、汇总 CSV/JSON/MD 和核验记录；原 models/、allweeks_results/、phase_compare/ 与两份冻结运行保持不变。
