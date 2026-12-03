# 按年报相位分层的评分

参照方法：B-grid。相位 = landmark 到下一个 4 月 30 日的月数。公司等权 = 公司内先平均周、再公司等权。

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
phase                      0-3     3-6     6-9    9-12     all
method                                                        
B-grid                  0.5043  0.1728  0.1868  0.3359  0.3699
B-native                0.4837  0.1806  0.1936  0.3320  0.3643
V1_Evidence             0.5325  0.1691  0.1782  0.3379  0.3749
allg:Evidence_param     0.4866  0.1799  0.1935  0.3336  0.3648
allg:Fixed              0.4852  0.1800  0.1928  0.3319  0.3643
allg:Pooled             0.4840  0.1807  0.1935  0.3320  0.3644
allg:Recent             0.5205  0.1736  0.1807  0.3321  0.3671
allleaf:Evidence_param  0.4894  0.1820  0.1979  0.3368  0.3699
allleaf:Fixed           0.4869  0.1834  0.1985  0.3361  0.3697
allleaf:Pooled          0.4855  0.1843  0.1997  0.3364  0.3700
allleaf:Recent          0.5245  0.1750  0.1824  0.3335  0.3703
first:Evidence_param    0.6675  0.1808  0.1753  0.3787  0.4364
first:Fixed             0.6639  0.1791  0.1747  0.3767  0.4347
first:Pooled            0.6634  0.1790  0.1748  0.3766  0.4347
first:Recent            0.6771  0.1846  0.1737  0.3778  0.4365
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
allleaf:Evidence_param  -3.0%   5.3%   5.9%   0.3%  -0.0%
allleaf:Fixed           -3.4%   6.1%   6.3%   0.1%  -0.1%
allleaf:Pooled          -3.7%   6.7%   6.9%   0.2%   0.0%
allleaf:Recent           4.0%   1.2%  -2.3%  -0.7%   0.1%
first:Evidence_param    32.4%   4.6%  -6.1%  12.8%  18.0%
first:Fixed             31.7%   3.6%  -6.5%  12.2%  17.5%
first:Pooled            31.5%   3.6%  -6.4%  12.1%  17.5%
first:Recent            34.3%   6.8%  -7.0%  12.5%  18.0%
```

## 6 个月退市 O/E（全部年度合并，公司等权）

```
phase                    0-3   3-6   6-9  9-12   all
method                                              
B-grid                  2.42  1.70  1.45  2.16  2.72
B-native                2.39  1.69  1.43  2.12  2.68
V1_Evidence             1.77  1.27  1.11  1.65  2.08
allg:Evidence_param     2.13  1.53  1.30  1.90  2.43
allg:Fixed              2.31  1.63  1.39  2.06  2.60
allg:Pooled             2.39  1.69  1.43  2.12  2.68
allg:Recent             1.53  1.11  0.97  1.44  1.81
allleaf:Evidence_param  2.07  1.47  1.27  1.95  2.44
allleaf:Fixed           2.27  1.61  1.38  2.13  2.64
allleaf:Pooled          2.36  1.67  1.43  2.20  2.73
allleaf:Recent          1.49  1.07  0.93  1.43  1.78
first:Evidence_param    3.60  2.60  2.26  3.50  4.41
first:Fixed             5.13  3.67  3.17  4.87  6.07
first:Pooled            5.48  3.93  3.39  5.19  6.45
first:Recent            2.92  2.12  1.82  2.79  3.53
```

## 6 个月恢复 O/E（全部年度合并，公司等权）

```
phase                     0-3   3-6   6-9  9-12   all
method                                               
B-grid                   1.53  0.98  0.05  0.39  0.74
B-native                 1.50  0.97  0.05  0.38  0.73
V1_Evidence              1.97  1.29  0.07  0.53  0.99
allg:Evidence_param      1.55  1.00  0.05  0.39  0.75
allg:Fixed               1.52  0.98  0.05  0.39  0.74
allg:Pooled              1.50  0.97  0.05  0.38  0.73
allg:Recent              2.06  1.36  0.07  0.54  1.03
allleaf:Evidence_param   1.57  1.01  0.05  0.39  0.75
allleaf:Fixed            1.53  0.98  0.05  0.38  0.73
allleaf:Pooled           1.51  0.96  0.05  0.37  0.72
allleaf:Recent           2.13  1.41  0.08  0.55  1.05
first:Evidence_param     7.69  5.68  0.49  3.20  5.05
first:Fixed              5.87  4.11  0.36  2.35  3.75
first:Pooled             5.71  3.97  0.34  2.24  3.61
first:Recent            10.89  9.05  0.92  5.42  8.09
```

## 12 个月联合 IBS（全部年度合并，公司等权）

```
phase                      0-3     3-6     6-9    9-12     all
method                                                        
B-grid                  0.4790  0.3650  0.3556  0.4117  0.4547
B-native                0.4801  0.3662  0.3638  0.4230  0.4577
V1_Evidence             0.4716  0.3770  0.3455  0.3880  0.4471
allg:Evidence_param     0.4817  0.3665  0.3626  0.4227  0.4569
allg:Fixed              0.4791  0.3660  0.3628  0.4215  0.4566
allg:Pooled             0.4800  0.3662  0.3640  0.4231  0.4578
allg:Recent             0.4693  0.3760  0.3475  0.3913  0.4416
allleaf:Evidence_param  0.4799  0.3710  0.3671  0.4236  0.4620
allleaf:Fixed           0.4801  0.3709  0.3682  0.4249  0.4629
allleaf:Pooled          0.4814  0.3712  0.3698  0.4272  0.4645
allleaf:Recent          0.4680  0.3817  0.3507  0.3897  0.4448
first:Evidence_param    0.5986  0.5321  0.4291  0.4131  0.5635
first:Fixed             0.5919  0.5233  0.4244  0.4109  0.5587
first:Pooled            0.5914  0.5220  0.4238  0.4109  0.5583
first:Recent            0.6059  0.5507  0.4403  0.4139  0.5703
```

## 12 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                     0-3    3-6    6-9   9-12    all
method                                                   
B-native                 0.2%   0.3%   2.3%   2.7%   0.7%
V1_Evidence             -1.5%   3.3%  -2.8%  -5.8%  -1.7%
allg:Evidence_param      0.6%   0.4%   2.0%   2.7%   0.5%
allg:Fixed               0.0%   0.3%   2.0%   2.4%   0.4%
allg:Pooled              0.2%   0.3%   2.4%   2.8%   0.7%
allg:Recent             -2.0%   3.0%  -2.3%  -5.0%  -2.9%
allleaf:Evidence_param   0.2%   1.6%   3.2%   2.9%   1.6%
allleaf:Fixed            0.2%   1.6%   3.6%   3.2%   1.8%
allleaf:Pooled           0.5%   1.7%   4.0%   3.8%   2.1%
allleaf:Recent          -2.3%   4.6%  -1.4%  -5.3%  -2.2%
first:Evidence_param    25.0%  45.8%  20.7%   0.3%  23.9%
first:Fixed             23.6%  43.4%  19.3%  -0.2%  22.9%
first:Pooled            23.5%  43.0%  19.2%  -0.2%  22.8%
first:Recent            26.5%  50.9%  23.8%   0.5%  25.4%
```

## 12 个月退市 O/E（全部年度合并，公司等权）

```
phase                    0-3   3-6   6-9  9-12   all
method                                              
B-grid                  1.60  1.40  1.76  1.85  2.02
B-native                1.57  1.38  1.74  1.82  1.99
V1_Evidence             1.19  1.04  1.33  1.42  1.55
allg:Evidence_param     1.43  1.28  1.61  1.68  1.84
allg:Fixed              1.53  1.34  1.69  1.77  1.94
allg:Pooled             1.58  1.39  1.74  1.83  2.00
allg:Recent             1.01  0.89  1.14  1.21  1.32
allleaf:Evidence_param  1.46  1.26  1.61  1.73  1.87
allleaf:Fixed           1.56  1.34  1.71  1.84  1.99
allleaf:Pooled          1.61  1.39  1.77  1.90  2.05
allleaf:Recent          1.01  0.88  1.12  1.22  1.31
first:Evidence_param    2.78  2.27  2.98  3.35  3.57
first:Fixed             3.87  3.19  4.11  4.50  4.83
first:Pooled            4.07  3.37  4.32  4.73  5.07
first:Recent            2.27  1.87  2.45  2.74  2.92
```

## 12 个月恢复 O/E（全部年度合并，公司等权）

```
phase                    0-3   3-6   6-9  9-12   all
method                                              
B-grid                  0.54  0.92  0.86  0.59  0.71
B-native                0.53  0.91  0.85  0.58  0.70
V1_Evidence             0.62  1.05  0.99  0.68  0.82
allg:Evidence_param     0.54  0.93  0.88  0.59  0.72
allg:Fixed              0.54  0.92  0.86  0.58  0.71
allg:Pooled             0.53  0.92  0.86  0.58  0.71
allg:Recent             0.63  1.07  1.01  0.70  0.84
allleaf:Evidence_param  0.55  0.96  0.89  0.60  0.74
allleaf:Fixed           0.54  0.94  0.88  0.59  0.72
allleaf:Pooled          0.54  0.93  0.87  0.59  0.72
allleaf:Recent          0.65  1.11  1.04  0.72  0.86
first:Evidence_param    1.25  2.04  1.94  1.41  1.65
first:Fixed             1.14  1.85  1.76  1.27  1.49
first:Pooled            1.12  1.83  1.73  1.25  1.47
first:Recent            1.62  2.55  2.48  1.87  2.13
```

## 18 个月联合 IBS（全部年度合并，公司等权）

```
phase                      0-3     3-6     6-9    9-12     all
method                                                        
B-grid                  0.5221  0.4707  0.5007  0.4852  0.5095
B-native                0.5245  0.4713  0.5049  0.4955  0.5163
V1_Evidence             0.5127  0.4703  0.4855  0.4606  0.4900
allg:Evidence_param     0.5246  0.4707  0.5027  0.4944  0.5152
allg:Fixed              0.5233  0.4709  0.5038  0.4939  0.5146
allg:Pooled             0.5243  0.4713  0.5050  0.4956  0.5162
allg:Recent             0.5115  0.4655  0.4787  0.4635  0.4882
allleaf:Evidence_param  0.5233  0.4731  0.5074  0.4951  0.5170
allleaf:Fixed           0.5239  0.4734  0.5083  0.4967  0.5184
allleaf:Pooled          0.5252  0.4739  0.5096  0.4989  0.5205
allleaf:Recent          0.5110  0.4681  0.4801  0.4618  0.4879
first:Evidence_param    0.6042  0.6073  0.5716  0.4697  0.5426
first:Fixed             0.6011  0.6050  0.5764  0.4712  0.5432
first:Pooled            0.6012  0.6050  0.5770  0.4718  0.5437
first:Recent            0.6109  0.6154  0.5694  0.4684  0.5427
```

## 18 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                     0-3    3-6    6-9   9-12    all
method                                                   
B-native                 0.5%   0.1%   0.8%   2.1%   1.3%
V1_Evidence             -1.8%  -0.1%  -3.0%  -5.1%  -3.8%
allg:Evidence_param      0.5%   0.0%   0.4%   1.9%   1.1%
allg:Fixed               0.2%   0.0%   0.6%   1.8%   1.0%
allg:Pooled              0.4%   0.1%   0.8%   2.1%   1.3%
allg:Recent             -2.0%  -1.1%  -4.4%  -4.5%  -4.2%
allleaf:Evidence_param   0.2%   0.5%   1.3%   2.1%   1.5%
allleaf:Fixed            0.4%   0.6%   1.5%   2.4%   1.8%
allleaf:Pooled           0.6%   0.7%   1.8%   2.8%   2.2%
allleaf:Recent          -2.1%  -0.6%  -4.1%  -4.8%  -4.2%
first:Evidence_param    15.7%  29.0%  14.1%  -3.2%   6.5%
first:Fixed             15.1%  28.5%  15.1%  -2.9%   6.6%
first:Pooled            15.1%  28.5%  15.2%  -2.8%   6.7%
first:Recent            17.0%  30.7%  13.7%  -3.5%   6.5%
```

## 18 个月退市 O/E（全部年度合并，公司等权）

```
phase                    0-3   3-6   6-9  9-12   all
method                                              
B-grid                  1.51  1.75  2.14  1.70  1.75
B-native                1.51  1.74  2.13  1.69  1.74
V1_Evidence             1.20  1.66  2.03  1.38  1.41
allg:Evidence_param     1.39  1.70  2.08  1.57  1.61
allg:Fixed              1.47  1.71  2.10  1.65  1.69
allg:Pooled             1.50  1.74  2.13  1.69  1.74
allg:Recent             1.02  1.31  1.62  1.18  1.21
allleaf:Evidence_param  1.40  1.71  2.14  1.61  1.65
allleaf:Fixed           1.48  1.73  2.15  1.70  1.74
allleaf:Pooled          1.52  1.75  2.19  1.74  1.78
allleaf:Recent          1.01  1.30  1.63  1.19  1.21
first:Evidence_param    1.47  2.08  2.58  1.70  1.73
first:Fixed             2.06  2.63  3.23  2.32  2.38
first:Pooled            2.16  2.71  3.32  2.42  2.49
first:Recent            1.18  1.57  1.95  1.37  1.40
```

## 18 个月恢复 O/E（全部年度合并，公司等权）

```
phase                    0-3   3-6   6-9  9-12   all
method                                              
B-grid                  0.88  0.86  0.70  0.72  0.74
B-native                0.88  0.86  0.70  0.72  0.74
V1_Evidence             0.99  0.92  0.75  0.82  0.84
allg:Evidence_param     0.90  0.86  0.70  0.74  0.76
allg:Fixed              0.88  0.86  0.70  0.73  0.74
allg:Pooled             0.88  0.86  0.70  0.72  0.74
allg:Recent             0.99  0.91  0.75  0.82  0.84
allleaf:Evidence_param  0.91  0.87  0.70  0.74  0.76
allleaf:Fixed           0.89  0.86  0.70  0.73  0.75
allleaf:Pooled          0.89  0.86  0.70  0.73  0.75
allleaf:Recent          1.01  0.92  0.76  0.83  0.85
first:Evidence_param    1.14  1.10  0.90  0.94  0.97
first:Fixed             1.10  1.08  0.89  0.91  0.93
first:Pooled            1.09  1.08  0.88  0.90  0.93
first:Recent            1.22  1.14  0.94  1.01  1.04
```

## 24 个月联合 IBS（全部年度合并，公司等权）

```
phase                      0-3     3-6     6-9    9-12     all
method                                                        
B-grid                  0.5881  0.4797  0.5348  0.5968  0.6049
B-native                0.5902  0.4822  0.5381  0.6007  0.6057
V1_Evidence             0.5772  0.4753  0.5193  0.5745  0.5878
allg:Evidence_param     0.5877  0.4815  0.5359  0.5972  0.6023
allg:Fixed              0.5892  0.4816  0.5370  0.5991  0.6042
allg:Pooled             0.5901  0.4822  0.5382  0.6008  0.6058
allg:Recent             0.5653  0.4723  0.5110  0.5626  0.5708
allleaf:Evidence_param  0.5857  0.4826  0.5405  0.6042  0.6105
allleaf:Fixed           0.5864  0.4829  0.5414  0.6055  0.6116
allleaf:Pooled          0.5874  0.4835  0.5428  0.6073  0.6134
allleaf:Recent          0.5658  0.4737  0.5124  0.5639  0.5738
first:Evidence_param    0.6482  0.5623  0.5902  0.6232  0.6773
first:Fixed             0.6575  0.5641  0.5987  0.6361  0.6896
first:Pooled            0.6587  0.5645  0.5998  0.6378  0.6913
first:Recent            0.6361  0.5660  0.5824  0.6051  0.6610
```

## 24 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                     0-3    3-6    6-9   9-12    all
method                                                   
B-native                 0.4%   0.5%   0.6%   0.6%   0.1%
V1_Evidence             -1.9%  -0.9%  -2.9%  -3.8%  -2.8%
allg:Evidence_param     -0.1%   0.4%   0.2%   0.1%  -0.4%
allg:Fixed               0.2%   0.4%   0.4%   0.4%  -0.1%
allg:Pooled              0.4%   0.5%   0.6%   0.7%   0.2%
allg:Recent             -3.9%  -1.5%  -4.5%  -5.7%  -5.6%
allleaf:Evidence_param  -0.4%   0.6%   1.1%   1.2%   0.9%
allleaf:Fixed           -0.3%   0.7%   1.2%   1.4%   1.1%
allleaf:Pooled          -0.1%   0.8%   1.5%   1.8%   1.4%
allleaf:Recent          -3.8%  -1.3%  -4.2%  -5.5%  -5.1%
first:Evidence_param    10.2%  17.2%  10.3%   4.4%  12.0%
first:Fixed             11.8%  17.6%  11.9%   6.6%  14.0%
first:Pooled            12.0%  17.7%  12.2%   6.9%  14.3%
first:Recent             8.2%  18.0%   8.9%   1.4%   9.3%
```

## 24 个月退市 O/E（全部年度合并，公司等权）

```
phase                    0-3   3-6   6-9  9-12   all
method                                              
B-grid                  2.31  1.55  1.99  2.24  2.28
B-native                2.29  1.54  1.97  2.22  2.26
V1_Evidence             2.25  1.51  1.94  2.18  2.22
allg:Evidence_param     2.23  1.51  1.93  2.17  2.21
allg:Fixed              2.26  1.52  1.95  2.20  2.24
allg:Pooled             2.29  1.54  1.97  2.22  2.26
allg:Recent             1.78  1.20  1.56  1.77  1.79
allleaf:Evidence_param  2.23  1.51  1.97  2.26  2.28
allleaf:Fixed           2.25  1.52  1.99  2.27  2.30
allleaf:Pooled          2.28  1.54  2.01  2.30  2.33
allleaf:Recent          1.76  1.19  1.56  1.79  1.81
first:Evidence_param    2.58  1.70  2.21  2.54  2.56
first:Fixed             3.09  2.04  2.65  3.03  3.06
first:Pooled            3.17  2.09  2.71  3.10  3.13
first:Recent            1.90  1.28  1.70  1.95  1.97
```

## 24 个月恢复 O/E（全部年度合并，公司等权）

```
phase                    0-3   3-6   6-9  9-12   all
method                                              
B-grid                  0.66  0.85  0.78  0.65  0.68
B-native                0.66  0.85  0.77  0.65  0.67
V1_Evidence             0.72  0.92  0.84  0.72  0.74
allg:Evidence_param     0.66  0.85  0.78  0.66  0.68
allg:Fixed              0.66  0.85  0.78  0.65  0.67
allg:Pooled             0.66  0.85  0.77  0.65  0.67
allg:Recent             0.70  0.90  0.83  0.70  0.72
allleaf:Evidence_param  0.67  0.86  0.78  0.65  0.68
allleaf:Fixed           0.67  0.86  0.78  0.65  0.67
allleaf:Pooled          0.67  0.85  0.77  0.65  0.67
allleaf:Recent          0.71  0.91  0.83  0.71  0.73
first:Evidence_param    0.80  1.03  0.94  0.80  0.82
first:Fixed             0.79  1.01  0.93  0.78  0.81
first:Pooled            0.79  1.01  0.93  0.78  0.81
first:Recent            0.83  1.07  0.98  0.84  0.87
```

