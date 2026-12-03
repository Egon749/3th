# 按年报相位分层的评分

参照方法：B-grid。相位 = landmark 到下一个 4 月 30 日的月数。公司等权 = 公司内先平均周、再公司等权。

## 预先指定的配对比较（全部年度、全部相位，联合 IBS，负值为前者更好）

```
 months                                        pair  difference relative    CI_low   CI_high  companies
      6           leaf:Evidence_param − allg:Recent   -0.001579   -0.43% -0.002830 -0.000312        134
      6           leaf:Evidence_param − allg:Pooled    0.001179    0.32% -0.001793  0.004491        134
      6                  shift:Pooled − allg:Pooled   -0.000224   -0.06% -0.003906  0.003564        134
      6          shift:Evidence_param − allg:Recent   -0.001721   -0.47% -0.002663 -0.000840        134
      6  shift:Evidence_param − leaf:Evidence_param   -0.000142   -0.04% -0.001184  0.000895        134
      6                 season:Pooled − allg:Pooled   -0.011937   -3.28% -0.023494  0.000975        134
      6                 season:Recent − allg:Recent   -0.014696    -4.0% -0.025305 -0.002430        134
      6 season:Evidence_param − allg:Evidence_param   -0.012193   -3.34% -0.023692  0.000886        134
     12           leaf:Evidence_param − allg:Recent    0.005093    1.15%  0.002642  0.007495        134
     12           leaf:Evidence_param − allg:Pooled   -0.011077   -2.42% -0.016945 -0.004396        134
     12                  shift:Pooled − allg:Pooled   -0.013836   -3.02% -0.021238 -0.005733        134
     12          shift:Evidence_param − allg:Recent    0.000755    0.17% -0.000453  0.001954        134
     12  shift:Evidence_param − leaf:Evidence_param   -0.004338   -0.97% -0.006208 -0.002230        134
     12                 season:Pooled − allg:Pooled   -0.014156   -3.09% -0.026724 -0.002926        134
     12                 season:Recent − allg:Recent   -0.012046   -2.73% -0.024377 -0.000381        134
     12 season:Evidence_param − allg:Evidence_param   -0.014582   -3.19% -0.027164 -0.003000        134
     18           leaf:Evidence_param − allg:Recent    0.009808    2.01%  0.006740  0.012813        133
     18           leaf:Evidence_param − allg:Pooled   -0.018226   -3.53% -0.026605 -0.009514        133
     18                  shift:Pooled − allg:Pooled   -0.024109   -4.67% -0.035031 -0.013195        133
     18          shift:Evidence_param − allg:Recent    0.000877    0.18% -0.001184  0.002980        133
     18  shift:Evidence_param − leaf:Evidence_param   -0.008930   -1.79% -0.011667 -0.005857        133
     18                 season:Pooled − allg:Pooled    0.003724    0.72% -0.004111  0.011495        133
     18                 season:Recent − allg:Recent    0.015866    3.25%  0.006346  0.025801        133
     18 season:Evidence_param − allg:Evidence_param    0.006187     1.2% -0.001943  0.014347        133
     24           leaf:Evidence_param − allg:Recent    0.011073    1.94%  0.006726  0.014929         81
     24           leaf:Evidence_param − allg:Pooled   -0.024023   -3.97% -0.033441 -0.015005         81
     24                  shift:Pooled − allg:Pooled   -0.036286   -5.99% -0.050551 -0.022057         81
     24          shift:Evidence_param − allg:Recent   -0.001803   -0.32% -0.005489  0.001845         81
     24  shift:Evidence_param − leaf:Evidence_param   -0.012877   -2.21% -0.017872 -0.007801         81
     24                 season:Pooled − allg:Pooled   -0.003514   -0.58% -0.010877  0.004910         81
     24                 season:Recent − allg:Recent   -0.002381   -0.42% -0.009723  0.006106         81
     24 season:Evidence_param − allg:Evidence_param   -0.003627    -0.6% -0.010957  0.004892         81
```

## 各期限成熟样本的相位构成（周数）

```
 year  months  0-3  3-6  6-9  9-12
 2023       6  656  662  628   826
 2023      12  578  614  628   810
 2023      18  578  584  550   750
 2023      24  428  464  550   725
 2024       6  531  564  555   739
 2024      12  414  489  555   713
 2024      18  414  434  412   590
 2024      24   19  124  412   526
 2025       6  685  676  689   757
 2025      12   45  265  689   628
 2025      18   45    0    0   156
```

## 6 个月联合 IBS（全部年度合并，公司等权）

```
phase                     0-3     3-6     6-9    9-12     all
method                                                       
B-grid                 0.5043  0.1728  0.1868  0.3359  0.3699
B-native               0.4837  0.1806  0.1936  0.3320  0.3643
V1_Evidence            0.5325  0.1691  0.1782  0.3379  0.3749
allg:Evidence_param    0.4866  0.1799  0.1935  0.3336  0.3648
allg:Fixed             0.4852  0.1800  0.1928  0.3319  0.3643
allg:Pooled            0.4840  0.1807  0.1935  0.3320  0.3644
allg:Recent            0.5205  0.1736  0.1807  0.3321  0.3671
leaf:Evidence_param    0.5045  0.1764  0.1872  0.3332  0.3656
leaf:Fixed             0.4852  0.1800  0.1928  0.3319  0.3643
leaf:Pooled            0.4840  0.1807  0.1935  0.3320  0.3644
leaf:Recent            0.5205  0.1736  0.1807  0.3321  0.3671
season:Evidence_param  0.4319  0.1929  0.1758  0.3322  0.3526
season:Fixed           0.4312  0.1943  0.1760  0.3298  0.3523
season:Pooled          0.4309  0.1953  0.1761  0.3292  0.3524
season:Recent          0.4523  0.1740  0.1733  0.3374  0.3524
shift:Evidence_param   0.5140  0.1749  0.1828  0.3315  0.3654
shift:Fixed            0.5094  0.1751  0.1843  0.3308  0.3644
shift:Pooled           0.5088  0.1750  0.1843  0.3306  0.3642
shift:Recent           0.5205  0.1736  0.1807  0.3321  0.3671
```

## 6 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                     0-3    3-6    6-9   9-12    all
method                                                   
B-native                -4.1%   4.5%   3.6%  -1.1%  -1.5%
V1_Evidence              5.6%  -2.1%  -4.6%   0.6%   1.3%
allg:Evidence_param     -3.5%   4.1%   3.6%  -0.7%  -1.4%
allg:Fixed              -3.8%   4.2%   3.2%  -1.2%  -1.5%
allg:Pooled             -4.0%   4.5%   3.6%  -1.2%  -1.5%
allg:Recent              3.2%   0.5%  -3.2%  -1.1%  -0.8%
leaf:Evidence_param      0.0%   2.1%   0.2%  -0.8%  -1.2%
leaf:Fixed              -3.8%   4.2%   3.2%  -1.2%  -1.5%
leaf:Pooled             -4.0%   4.5%   3.6%  -1.2%  -1.5%
leaf:Recent              3.2%   0.5%  -3.2%  -1.1%  -0.8%
season:Evidence_param  -14.4%  11.6%  -5.9%  -1.1%  -4.7%
season:Fixed           -14.5%  12.4%  -5.8%  -1.8%  -4.8%
season:Pooled          -14.6%  13.0%  -5.7%  -2.0%  -4.7%
season:Recent          -10.3%   0.7%  -7.2%   0.4%  -4.7%
shift:Evidence_param     1.9%   1.2%  -2.1%  -1.3%  -1.2%
shift:Fixed              1.0%   1.3%  -1.3%  -1.5%  -1.5%
shift:Pooled             0.9%   1.3%  -1.3%  -1.6%  -1.6%
shift:Recent             3.2%   0.5%  -3.2%  -1.1%  -0.8%
```

## 6 个月退市 O/E（全部年度合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 2.42  1.70  1.45  2.16  2.72
B-native               2.39  1.69  1.43  2.12  2.68
V1_Evidence            1.77  1.27  1.11  1.65  2.08
allg:Evidence_param    2.13  1.53  1.30  1.90  2.43
allg:Fixed             2.31  1.63  1.39  2.06  2.60
allg:Pooled            2.39  1.69  1.43  2.12  2.68
allg:Recent            1.53  1.11  0.97  1.44  1.81
leaf:Evidence_param    1.59  1.15  1.01  1.49  1.89
leaf:Fixed             2.31  1.63  1.39  2.06  2.60
leaf:Pooled            2.39  1.69  1.43  2.12  2.68
leaf:Recent            1.53  1.11  0.97  1.44  1.81
season:Evidence_param  1.33  1.81  4.66  1.75  2.53
season:Fixed           1.40  1.86  4.97  1.88  2.66
season:Pooled          1.45  1.91  5.12  1.94  2.74
season:Recent          0.94  1.27  3.46  1.34  1.86
shift:Evidence_param   1.53  1.10  0.96  1.43  1.81
shift:Fixed            1.59  1.13  0.98  1.47  1.85
shift:Pooled           1.60  1.13  0.98  1.47  1.85
shift:Recent           1.53  1.11  0.97  1.44  1.81
```

## 6 个月恢复 O/E（全部年度合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 1.53  0.98  0.05  0.39  0.74
B-native               1.50  0.97  0.05  0.38  0.73
V1_Evidence            1.97  1.29  0.07  0.53  0.99
allg:Evidence_param    1.55  1.00  0.05  0.39  0.75
allg:Fixed             1.52  0.98  0.05  0.39  0.74
allg:Pooled            1.50  0.97  0.05  0.38  0.73
allg:Recent            2.06  1.36  0.07  0.54  1.03
leaf:Evidence_param    1.84  1.20  0.06  0.47  0.90
leaf:Fixed             1.52  0.98  0.05  0.39  0.74
leaf:Pooled            1.50  0.97  0.05  0.38  0.73
leaf:Recent            2.06  1.36  0.07  0.54  1.03
season:Evidence_param  1.09  0.62  0.11  0.69  0.75
season:Fixed           1.07  0.61  0.11  0.69  0.74
season:Pooled          1.06  0.61  0.11  0.68  0.73
season:Recent          1.43  0.78  0.15  0.97  0.98
shift:Evidence_param   1.97  1.29  0.07  0.51  0.97
shift:Fixed            1.89  1.22  0.07  0.48  0.92
shift:Pooled           1.88  1.22  0.07  0.48  0.92
shift:Recent           2.06  1.36  0.07  0.54  1.03
```

## 12 个月联合 IBS（全部年度合并，公司等权）

```
phase                     0-3     3-6     6-9    9-12     all
method                                                       
B-grid                 0.4790  0.3650  0.3556  0.4117  0.4547
B-native               0.4801  0.3662  0.3638  0.4230  0.4577
V1_Evidence            0.4716  0.3770  0.3455  0.3880  0.4471
allg:Evidence_param    0.4817  0.3665  0.3626  0.4227  0.4569
allg:Fixed             0.4791  0.3660  0.3628  0.4215  0.4566
allg:Pooled            0.4800  0.3662  0.3640  0.4231  0.4578
allg:Recent            0.4693  0.3760  0.3475  0.3913  0.4416
leaf:Evidence_param    0.4728  0.3717  0.3540  0.4034  0.4467
leaf:Fixed             0.4791  0.3660  0.3628  0.4215  0.4566
leaf:Pooled            0.4800  0.3662  0.3640  0.4231  0.4578
leaf:Recent            0.4693  0.3760  0.3475  0.3913  0.4416
season:Evidence_param  0.4778  0.3641  0.3521  0.3944  0.4423
season:Fixed           0.4735  0.3659  0.3542  0.3930  0.4429
season:Pooled          0.4740  0.3668  0.3551  0.3932  0.4437
season:Recent          0.4597  0.3564  0.3395  0.3805  0.4296
shift:Evidence_param   0.4692  0.3757  0.3502  0.3934  0.4424
shift:Fixed            0.4708  0.3754  0.3526  0.3964  0.4440
shift:Pooled           0.4708  0.3752  0.3527  0.3964  0.4440
shift:Recent           0.4693  0.3760  0.3475  0.3913  0.4416
```

## 12 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                    0-3    3-6    6-9   9-12    all
method                                                  
B-native                0.2%   0.3%   2.3%   2.7%   0.7%
V1_Evidence            -1.5%   3.3%  -2.8%  -5.8%  -1.7%
allg:Evidence_param     0.6%   0.4%   2.0%   2.7%   0.5%
allg:Fixed              0.0%   0.3%   2.0%   2.4%   0.4%
allg:Pooled             0.2%   0.3%   2.4%   2.8%   0.7%
allg:Recent            -2.0%   3.0%  -2.3%  -5.0%  -2.9%
leaf:Evidence_param    -1.3%   1.8%  -0.4%  -2.0%  -1.8%
leaf:Fixed              0.0%   0.3%   2.0%   2.4%   0.4%
leaf:Pooled             0.2%   0.3%   2.4%   2.8%   0.7%
leaf:Recent            -2.0%   3.0%  -2.3%  -5.0%  -2.9%
season:Evidence_param  -0.3%  -0.2%  -1.0%  -4.2%  -2.7%
season:Fixed           -1.1%   0.2%  -0.4%  -4.5%  -2.6%
season:Pooled          -1.0%   0.5%  -0.2%  -4.5%  -2.4%
season:Recent          -4.0%  -2.4%  -4.5%  -7.6%  -5.5%
shift:Evidence_param   -2.0%   2.9%  -1.5%  -4.4%  -2.7%
shift:Fixed            -1.7%   2.8%  -0.8%  -3.7%  -2.4%
shift:Pooled           -1.7%   2.8%  -0.8%  -3.7%  -2.4%
shift:Recent           -2.0%   3.0%  -2.3%  -5.0%  -2.9%
```

## 12 个月退市 O/E（全部年度合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 1.60  1.40  1.76  1.85  2.02
B-native               1.57  1.38  1.74  1.82  1.99
V1_Evidence            1.19  1.04  1.33  1.42  1.55
allg:Evidence_param    1.43  1.28  1.61  1.68  1.84
allg:Fixed             1.53  1.34  1.69  1.77  1.94
allg:Pooled            1.58  1.39  1.74  1.83  2.00
allg:Recent            1.01  0.89  1.14  1.21  1.32
leaf:Evidence_param    1.08  0.95  1.22  1.30  1.41
leaf:Fixed             1.53  1.34  1.69  1.77  1.94
leaf:Pooled            1.58  1.39  1.74  1.83  2.00
leaf:Recent            1.01  0.89  1.14  1.21  1.32
season:Evidence_param  1.34  1.50  1.79  1.59  1.90
season:Fixed           1.43  1.54  1.85  1.67  1.97
season:Pooled          1.48  1.57  1.89  1.71  2.02
season:Recent          0.96  1.07  1.30  1.20  1.41
shift:Evidence_param   1.03  0.90  1.15  1.23  1.34
shift:Fixed            1.04  0.90  1.15  1.23  1.34
shift:Pooled           1.05  0.90  1.15  1.23  1.34
shift:Recent           1.01  0.89  1.14  1.21  1.32
```

## 12 个月恢复 O/E（全部年度合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 0.54  0.92  0.86  0.59  0.71
B-native               0.53  0.91  0.85  0.58  0.70
V1_Evidence            0.62  1.05  0.99  0.68  0.82
allg:Evidence_param    0.54  0.93  0.88  0.59  0.72
allg:Fixed             0.54  0.92  0.86  0.58  0.71
allg:Pooled            0.53  0.92  0.86  0.58  0.71
allg:Recent            0.63  1.07  1.01  0.70  0.84
leaf:Evidence_param    0.61  1.04  0.98  0.67  0.81
leaf:Fixed             0.54  0.92  0.86  0.58  0.71
leaf:Pooled            0.53  0.92  0.86  0.58  0.71
leaf:Recent            0.63  1.07  1.01  0.70  0.84
season:Evidence_param  0.59  0.91  0.86  0.60  0.72
season:Fixed           0.58  0.90  0.85  0.59  0.71
season:Pooled          0.58  0.89  0.84  0.58  0.71
season:Recent          0.73  1.08  1.01  0.71  0.85
shift:Evidence_param   0.64  1.09  1.03  0.71  0.85
shift:Fixed            0.64  1.10  1.03  0.70  0.85
shift:Pooled           0.64  1.11  1.03  0.70  0.85
shift:Recent           0.63  1.07  1.01  0.70  0.84
```

## 18 个月联合 IBS（全部年度合并，公司等权）

```
phase                     0-3     3-6     6-9    9-12     all
method                                                       
B-grid                 0.5221  0.4707  0.5007  0.4852  0.5095
B-native               0.5245  0.4713  0.5049  0.4955  0.5163
V1_Evidence            0.5127  0.4703  0.4855  0.4606  0.4900
allg:Evidence_param    0.5246  0.4707  0.5027  0.4944  0.5152
allg:Fixed             0.5233  0.4709  0.5038  0.4939  0.5146
allg:Pooled            0.5243  0.4713  0.5050  0.4956  0.5162
allg:Recent            0.5115  0.4655  0.4787  0.4635  0.4882
leaf:Evidence_param    0.5156  0.4673  0.4887  0.4753  0.4980
leaf:Fixed             0.5233  0.4709  0.5038  0.4939  0.5146
leaf:Pooled            0.5243  0.4713  0.5050  0.4956  0.5162
leaf:Recent            0.5115  0.4655  0.4787  0.4635  0.4882
season:Evidence_param  0.5248  0.4792  0.5096  0.4888  0.5214
season:Fixed           0.5223  0.4799  0.5111  0.4871  0.5196
season:Pooled          0.5227  0.4809  0.5121  0.4872  0.5200
season:Recent          0.5110  0.4607  0.4884  0.4743  0.5041
shift:Evidence_param   0.5117  0.4658  0.4802  0.4646  0.4891
shift:Fixed            0.5145  0.4673  0.4824  0.4679  0.4920
shift:Pooled           0.5145  0.4674  0.4825  0.4680  0.4921
shift:Recent           0.5115  0.4655  0.4787  0.4635  0.4882
```

## 18 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                    0-3    3-6    6-9   9-12    all
method                                                  
B-native                0.5%   0.1%   0.8%   2.1%   1.3%
V1_Evidence            -1.8%  -0.1%  -3.0%  -5.1%  -3.8%
allg:Evidence_param     0.5%   0.0%   0.4%   1.9%   1.1%
allg:Fixed              0.2%   0.0%   0.6%   1.8%   1.0%
allg:Pooled             0.4%   0.1%   0.8%   2.1%   1.3%
allg:Recent            -2.0%  -1.1%  -4.4%  -4.5%  -4.2%
leaf:Evidence_param    -1.2%  -0.7%  -2.4%  -2.0%  -2.3%
leaf:Fixed              0.2%   0.0%   0.6%   1.8%   1.0%
leaf:Pooled             0.4%   0.1%   0.8%   2.1%   1.3%
leaf:Recent            -2.0%  -1.1%  -4.4%  -4.5%  -4.2%
season:Evidence_param   0.5%   1.8%   1.8%   0.7%   2.3%
season:Fixed            0.0%   2.0%   2.1%   0.4%   2.0%
season:Pooled           0.1%   2.2%   2.3%   0.4%   2.1%
season:Recent          -2.1%  -2.1%  -2.5%  -2.2%  -1.1%
shift:Evidence_param   -2.0%  -1.1%  -4.1%  -4.2%  -4.0%
shift:Fixed            -1.5%  -0.7%  -3.7%  -3.6%  -3.4%
shift:Pooled           -1.5%  -0.7%  -3.6%  -3.5%  -3.4%
shift:Recent           -2.0%  -1.1%  -4.4%  -4.5%  -4.2%
```

## 18 个月退市 O/E（全部年度合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 1.51  1.75  2.14  1.70  1.75
B-native               1.51  1.74  2.13  1.69  1.74
V1_Evidence            1.20  1.66  2.03  1.38  1.41
allg:Evidence_param    1.39  1.70  2.08  1.57  1.61
allg:Fixed             1.47  1.71  2.10  1.65  1.69
allg:Pooled            1.50  1.74  2.13  1.69  1.74
allg:Recent            1.02  1.31  1.62  1.18  1.21
leaf:Evidence_param    1.07  1.42  1.76  1.24  1.27
leaf:Fixed             1.47  1.71  2.10  1.65  1.69
leaf:Pooled            1.50  1.74  2.13  1.69  1.74
leaf:Recent            1.02  1.31  1.62  1.18  1.21
season:Evidence_param  1.20  1.75  2.49  1.41  1.47
season:Fixed           1.26  1.77  2.52  1.48  1.54
season:Pooled          1.29  1.79  2.56  1.51  1.58
season:Recent          0.91  1.38  1.86  1.08  1.12
shift:Evidence_param   1.00  1.28  1.58  1.16  1.18
shift:Fixed            0.98  1.27  1.57  1.13  1.15
shift:Pooled           0.98  1.27  1.57  1.12  1.15
shift:Recent           1.02  1.31  1.62  1.18  1.21
```

## 18 个月恢复 O/E（全部年度合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 0.88  0.86  0.70  0.72  0.74
B-native               0.88  0.86  0.70  0.72  0.74
V1_Evidence            0.99  0.92  0.75  0.82  0.84
allg:Evidence_param    0.90  0.86  0.70  0.74  0.76
allg:Fixed             0.88  0.86  0.70  0.73  0.74
allg:Pooled            0.88  0.86  0.70  0.72  0.74
allg:Recent            0.99  0.91  0.75  0.82  0.84
leaf:Evidence_param    0.97  0.90  0.74  0.80  0.82
leaf:Fixed             0.88  0.86  0.70  0.73  0.74
leaf:Pooled            0.88  0.86  0.70  0.72  0.74
leaf:Recent            0.99  0.91  0.75  0.82  0.84
season:Evidence_param  0.86  0.80  0.75  0.77  0.77
season:Fixed           0.85  0.80  0.74  0.76  0.76
season:Pooled          0.85  0.80  0.74  0.75  0.75
season:Recent          0.93  0.85  0.79  0.84  0.84
shift:Evidence_param   1.01  0.93  0.77  0.84  0.86
shift:Fixed            1.03  0.95  0.78  0.86  0.88
shift:Pooled           1.04  0.95  0.78  0.86  0.88
shift:Recent           0.99  0.91  0.75  0.82  0.84
```

## 24 个月联合 IBS（全部年度合并，公司等权）

```
phase                     0-3     3-6     6-9    9-12     all
method                                                       
B-grid                 0.5881  0.4797  0.5348  0.5968  0.6049
B-native               0.5902  0.4822  0.5381  0.6007  0.6057
V1_Evidence            0.5772  0.4753  0.5193  0.5745  0.5878
allg:Evidence_param    0.5877  0.4815  0.5359  0.5972  0.6023
allg:Fixed             0.5892  0.4816  0.5370  0.5991  0.6042
allg:Pooled            0.5901  0.4822  0.5382  0.6008  0.6058
allg:Recent            0.5653  0.4723  0.5110  0.5626  0.5708
leaf:Evidence_param    0.5711  0.4765  0.5209  0.5750  0.5818
leaf:Fixed             0.5892  0.4816  0.5370  0.5991  0.6042
leaf:Pooled            0.5901  0.4822  0.5382  0.6008  0.6058
leaf:Recent            0.5653  0.4723  0.5110  0.5626  0.5708
season:Evidence_param  0.5861  0.4924  0.5430  0.5810  0.5987
season:Fixed           0.5879  0.4932  0.5445  0.5832  0.6008
season:Pooled          0.5889  0.4941  0.5456  0.5846  0.6023
season:Recent          0.5626  0.4738  0.5194  0.5531  0.5684
shift:Evidence_param   0.5622  0.4728  0.5106  0.5605  0.5689
shift:Fixed            0.5624  0.4742  0.5121  0.5611  0.5695
shift:Pooled           0.5624  0.4743  0.5121  0.5611  0.5696
shift:Recent           0.5653  0.4723  0.5110  0.5626  0.5708
```

## 24 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                    0-3    3-6    6-9   9-12    all
method                                                  
B-native                0.4%   0.5%   0.6%   0.6%   0.1%
V1_Evidence            -1.9%  -0.9%  -2.9%  -3.8%  -2.8%
allg:Evidence_param    -0.1%   0.4%   0.2%   0.1%  -0.4%
allg:Fixed              0.2%   0.4%   0.4%   0.4%  -0.1%
allg:Pooled             0.4%   0.5%   0.6%   0.7%   0.2%
allg:Recent            -3.9%  -1.5%  -4.5%  -5.7%  -5.6%
leaf:Evidence_param    -2.9%  -0.7%  -2.6%  -3.7%  -3.8%
leaf:Fixed              0.2%   0.4%   0.4%   0.4%  -0.1%
leaf:Pooled             0.4%   0.5%   0.6%   0.7%   0.2%
leaf:Recent            -3.9%  -1.5%  -4.5%  -5.7%  -5.6%
season:Evidence_param  -0.3%   2.7%   1.5%  -2.6%  -1.0%
season:Fixed           -0.0%   2.8%   1.8%  -2.3%  -0.7%
season:Pooled           0.1%   3.0%   2.0%  -2.1%  -0.4%
season:Recent          -4.3%  -1.2%  -2.9%  -7.3%  -6.0%
shift:Evidence_param   -4.4%  -1.4%  -4.5%  -6.1%  -5.9%
shift:Fixed            -4.4%  -1.1%  -4.3%  -6.0%  -5.8%
shift:Pooled           -4.4%  -1.1%  -4.2%  -6.0%  -5.8%
shift:Recent           -3.9%  -1.5%  -4.5%  -5.7%  -5.6%
```

## 24 个月退市 O/E（全部年度合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 2.31  1.55  1.99  2.24  2.28
B-native               2.29  1.54  1.97  2.22  2.26
V1_Evidence            2.25  1.51  1.94  2.18  2.22
allg:Evidence_param    2.23  1.51  1.93  2.17  2.21
allg:Fixed             2.26  1.52  1.95  2.20  2.24
allg:Pooled            2.29  1.54  1.97  2.22  2.26
allg:Recent            1.78  1.20  1.56  1.77  1.79
leaf:Evidence_param    1.93  1.28  1.66  1.87  1.90
leaf:Fixed             2.26  1.52  1.95  2.20  2.24
leaf:Pooled            2.29  1.54  1.97  2.22  2.26
leaf:Recent            1.78  1.20  1.56  1.77  1.79
season:Evidence_param  2.08  1.59  2.04  2.11  2.21
season:Fixed           2.11  1.60  2.07  2.14  2.24
season:Pooled          2.14  1.62  2.09  2.16  2.27
season:Recent          1.71  1.30  1.67  1.75  1.83
shift:Evidence_param   1.70  1.14  1.47  1.67  1.70
shift:Fixed            1.65  1.11  1.44  1.64  1.66
shift:Pooled           1.65  1.11  1.44  1.63  1.66
shift:Recent           1.78  1.20  1.56  1.77  1.79
```

## 24 个月恢复 O/E（全部年度合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 0.66  0.85  0.78  0.65  0.68
B-native               0.66  0.85  0.77  0.65  0.67
V1_Evidence            0.72  0.92  0.84  0.72  0.74
allg:Evidence_param    0.66  0.85  0.78  0.66  0.68
allg:Fixed             0.66  0.85  0.78  0.65  0.67
allg:Pooled            0.66  0.85  0.77  0.65  0.67
allg:Recent            0.70  0.90  0.83  0.70  0.72
leaf:Evidence_param    0.69  0.89  0.81  0.69  0.71
leaf:Fixed             0.66  0.85  0.78  0.65  0.67
leaf:Pooled            0.66  0.85  0.77  0.65  0.67
leaf:Recent            0.70  0.90  0.83  0.70  0.72
season:Evidence_param  0.67  0.84  0.78  0.67  0.68
season:Fixed           0.66  0.83  0.78  0.67  0.68
season:Pooled          0.66  0.83  0.78  0.66  0.68
season:Recent          0.69  0.89  0.84  0.71  0.73
shift:Evidence_param   0.72  0.92  0.85  0.72  0.74
shift:Fixed            0.72  0.93  0.86  0.73  0.75
shift:Pooled           0.73  0.94  0.86  0.73  0.75
shift:Recent           0.70  0.90  0.83  0.70  0.72
```

