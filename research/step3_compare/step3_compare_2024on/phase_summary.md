# 按年报相位分层的评分

参照方法：B-grid。评价年份：2024、2025。相位 = landmark 到下一个 4 月 30 日的月数。公司等权 = 公司内先平均周、再公司等权。

## 预先指定的配对比较（2024、2025 年、全部相位，联合 IBS，负值为前者更好）

```
 months                                      pair  difference relative    CI_low   CI_high  companies
      6                exB:Pooled − season:Pooled    0.000644    0.19% -0.000733  0.002127         98
      6                  exR:Pooled − allg:Pooled   -0.020239   -5.64% -0.033043 -0.008544         98
      6                  exM:Pooled − allg:Pooled   -0.016955   -4.73% -0.032170 -0.001685         98
      6                   exM:Pooled − exB:Pooled    0.000000     0.0%  0.000000  0.000000         98
      6                  exR:Recent − allg:Recent   -0.019679   -5.43% -0.029082 -0.010971         98
      6                  exM:Recent − allg:Recent   -0.016782   -4.63% -0.031127 -0.002800         98
      6 sxM:Evidence_param − shift:Evidence_param   -0.017294    -4.8% -0.031618 -0.002884         98
      6 sxR:Evidence_param − shift:Evidence_param   -0.019936   -5.53% -0.029883 -0.010758         98
      6          sxM:Evidence_param − allg:Recent   -0.019085   -5.27% -0.033720 -0.004583         98
      6          sxM:Evidence_param − allg:Pooled   -0.015250   -4.25% -0.028027 -0.002554         98
      6           sxM:Evidence_param − exM:Recent   -0.002302   -0.67% -0.003585 -0.000989         98
      6          sxR:Evidence_param − allg:Recent   -0.021727    -6.0% -0.031716 -0.012587         98
      6           sxR:Evidence_param − exR:Recent   -0.002048    -0.6% -0.003277 -0.000806         98
      6                    ty:Pooled − exM:Pooled   -0.000036   -0.01% -0.005583  0.005166         98
      6                    ty:Recent − exM:Recent    0.000369    0.11% -0.006924  0.007022         98
      6   sty:Evidence_param − sxM:Evidence_param    0.001731     0.5% -0.005801  0.008556         98
      6          sty:Evidence_param − allg:Recent   -0.017354   -4.79% -0.030320 -0.004110         98
     12                exB:Pooled − season:Pooled    0.001941    0.47%  0.000818  0.003245         98
     12                  exR:Pooled − allg:Pooled   -0.025082   -5.77% -0.034974 -0.015165         98
     12                  exM:Pooled − allg:Pooled   -0.018703    -4.3% -0.032656 -0.004245         98
     12                   exM:Pooled − exB:Pooled    0.000000     0.0%  0.000000  0.000000         98
     12                  exR:Recent − allg:Recent   -0.016098   -3.87% -0.023631 -0.008244         98
     12                  exM:Recent − allg:Recent   -0.013113   -3.15% -0.026712  0.001583         98
     12 sxM:Evidence_param − shift:Evidence_param   -0.014194    -3.4% -0.028204  0.000524         98
     12 sxR:Evidence_param − shift:Evidence_param   -0.016818   -4.03% -0.024799 -0.008749         98
     12          sxM:Evidence_param − allg:Recent   -0.012522   -3.01% -0.026483  0.001872         98
     12          sxM:Evidence_param − allg:Pooled   -0.031884   -7.33% -0.042561 -0.020242         98
     12           sxM:Evidence_param − exM:Recent    0.000591    0.15% -0.000811  0.002171         98
     12          sxR:Evidence_param − allg:Recent   -0.015146   -3.64% -0.022870 -0.007311         98
     12           sxR:Evidence_param − exR:Recent    0.000952    0.24% -0.000616  0.002606         98
     12                    ty:Pooled − exM:Pooled    0.000508    0.12% -0.004185  0.005190         98
     12                    ty:Recent − exM:Recent    0.004544    1.13% -0.002061  0.010847         98
     12   sty:Evidence_param − sxM:Evidence_param    0.004648    1.15% -0.002026  0.011003         98
     12          sty:Evidence_param − allg:Recent   -0.007874   -1.89% -0.021561  0.008603         98
     18                exB:Pooled − season:Pooled    0.002154    0.43%  0.001013  0.003289         97
     18                  exR:Pooled − allg:Pooled   -0.014088   -2.85% -0.019513 -0.008701         97
     18                  exM:Pooled − allg:Pooled    0.005714    1.16% -0.004212  0.015455         97
     18                   exM:Pooled − exB:Pooled    0.000000     0.0%  0.000000  0.000000         97
     18                  exR:Recent − allg:Recent   -0.011068   -2.41% -0.015459 -0.007026         97
     18                  exM:Recent − allg:Recent    0.025147    5.47%  0.012465  0.037254         97
     18 sxM:Evidence_param − shift:Evidence_param    0.025052    5.42%  0.013006  0.037188         97
     18 sxR:Evidence_param − shift:Evidence_param   -0.009760   -2.11% -0.014175 -0.005719         97
     18          sxM:Evidence_param − allg:Recent    0.027335    5.95%  0.016105  0.038477         97
     18          sxM:Evidence_param − allg:Pooled   -0.006497   -1.32% -0.024733  0.010928         97
     18           sxM:Evidence_param − exM:Recent    0.002188    0.45% -0.000255  0.004807         97
     18          sxR:Evidence_param − allg:Recent   -0.007477   -1.63% -0.011395 -0.003546         97
     18           sxR:Evidence_param − exR:Recent    0.003591     0.8%  0.001157  0.006102         97
     18                    ty:Pooled − exM:Pooled   -0.012907   -2.58% -0.019903 -0.005380         97
     18                    ty:Recent − exM:Recent   -0.030115   -6.21% -0.042619 -0.017033         97
     18   sty:Evidence_param − sxM:Evidence_param   -0.029529   -6.06% -0.041350 -0.016751         97
     18          sty:Evidence_param − allg:Recent   -0.002194   -0.48% -0.012902  0.008541         97
     24                exB:Pooled − season:Pooled    0.001441    0.24%  0.000325  0.002732         45
     24                  exR:Pooled − allg:Pooled   -0.017151   -2.79% -0.022175 -0.012169         45
     24                  exM:Pooled − allg:Pooled   -0.007949   -1.29% -0.017862  0.002541         45
     24                   exM:Pooled − exB:Pooled    0.000000     0.0%  0.000000  0.000000         45
     24                  exR:Recent − allg:Recent   -0.012155   -2.15% -0.017073 -0.007652         45
     24                  exM:Recent − allg:Recent   -0.003496   -0.62% -0.014059  0.007298         45
     24 sxM:Evidence_param − shift:Evidence_param   -0.002541   -0.45% -0.013946  0.008840         45
     24 sxR:Evidence_param − shift:Evidence_param   -0.011858    -2.1% -0.017226 -0.006896         45
     24          sxM:Evidence_param − allg:Recent   -0.003090   -0.55% -0.014952  0.008502         45
     24          sxM:Evidence_param − allg:Pooled   -0.052074   -8.48% -0.072096 -0.031856         45
     24           sxM:Evidence_param − exM:Recent    0.000406    0.07% -0.005011  0.005933         45
     24          sxR:Evidence_param − allg:Recent   -0.012406    -2.2% -0.021501 -0.004023         45
     24           sxR:Evidence_param − exR:Recent   -0.000251   -0.05% -0.005786  0.004984         45
     24                    ty:Pooled − exM:Pooled    0.006817    1.12%  0.002009  0.013443         45
     24                    ty:Recent − exM:Recent    0.012901     2.3%  0.006036  0.021179         45
     24   sty:Evidence_param − sxM:Evidence_param    0.011176    1.99%  0.003763  0.020015         45
     24          sty:Evidence_param − allg:Recent    0.008087    1.43% -0.006731  0.022830         45
```

## 各期限成熟样本的相位构成（周数）

```
 year  months  0-3  3-6  6-9  9-12
 2024       6  531  564  555   739
 2024      12  414  489  555   713
 2024      18  414  434  412   590
 2024      24   19  124  412   526
 2025       6  685  676  689   757
 2025      12   45  265  689   628
 2025      18   45    0    0   156
```

## 6 个月联合 IBS（2024、2025 年合并，公司等权）

```
phase                     0-3     3-6     6-9    9-12     all
method                                                       
B-grid                 0.5002  0.1943  0.2042  0.3058  0.3645
B-native               0.4782  0.2008  0.2102  0.3031  0.3585
V1_Evidence            0.5336  0.1916  0.1951  0.3073  0.3697
allg:Evidence_param    0.4822  0.2000  0.2101  0.3053  0.3592
allg:Fixed             0.4802  0.2002  0.2092  0.3030  0.3585
allg:Pooled            0.4786  0.2009  0.2101  0.3031  0.3586
allg:Recent            0.5237  0.1955  0.1964  0.3033  0.3624
exB:Evidence_param     0.4148  0.2000  0.1938  0.3040  0.3423
exB:Fixed              0.4133  0.2015  0.1939  0.3005  0.3416
exB:Pooled             0.4127  0.2027  0.1941  0.2995  0.3416
exB:Recent             0.4482  0.1827  0.1904  0.3130  0.3456
exM:Evidence_param     0.4148  0.2000  0.1938  0.3040  0.3423
exM:Fixed              0.4133  0.2015  0.1939  0.3005  0.3416
exM:Pooled             0.4127  0.2027  0.1941  0.2995  0.3416
exM:Recent             0.4482  0.1827  0.1904  0.3130  0.3456
exR:Evidence_param     0.4164  0.1976  0.1854  0.2944  0.3387
exR:Fixed              0.4155  0.1981  0.1844  0.2918  0.3382
exR:Pooled             0.4153  0.1989  0.1842  0.2915  0.3383
exR:Recent             0.4497  0.1856  0.1865  0.2988  0.3427
season:Evidence_param  0.4196  0.1998  0.1967  0.3035  0.3414
season:Fixed           0.4184  0.2013  0.1969  0.3002  0.3409
season:Pooled          0.4179  0.2025  0.1970  0.2993  0.3410
season:Recent          0.4511  0.1826  0.1939  0.3109  0.3438
shift:Evidence_param   0.5173  0.1958  0.1980  0.3030  0.3606
shift:Fixed            0.5117  0.1955  0.1995  0.3022  0.3594
shift:Pooled           0.5110  0.1953  0.1994  0.3019  0.3591
shift:Recent           0.5237  0.1955  0.1964  0.3033  0.3624
sty:Evidence_param     0.4357  0.1851  0.1913  0.3018  0.3451
sty:Fixed              0.4329  0.1849  0.1898  0.3006  0.3440
sty:Pooled             0.4327  0.1846  0.1895  0.3004  0.3438
sty:Recent             0.4409  0.1843  0.1912  0.3020  0.3460
sxM:Evidence_param     0.4413  0.1838  0.1903  0.3112  0.3433
sxM:Fixed              0.4364  0.1848  0.1905  0.3084  0.3419
sxM:Pooled             0.4359  0.1848  0.1905  0.3077  0.3416
sxM:Recent             0.4482  0.1827  0.1904  0.3130  0.3456
sxR:Evidence_param     0.4427  0.1862  0.1858  0.2977  0.3407
sxR:Fixed              0.4378  0.1850  0.1842  0.2951  0.3383
sxR:Pooled             0.4374  0.1846  0.1839  0.2947  0.3380
sxR:Recent             0.4497  0.1856  0.1865  0.2988  0.3427
ty:Evidence_param      0.4124  0.1980  0.1902  0.2975  0.3423
ty:Fixed               0.4109  0.1984  0.1890  0.2946  0.3414
ty:Pooled              0.4108  0.1993  0.1888  0.2943  0.3416
ty:Recent              0.4409  0.1843  0.1912  0.3020  0.3460
```

## 6 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                     0-3    3-6     6-9   9-12    all
method                                                    
B-native                -4.4%   3.3%    2.9%  -0.9%  -1.7%
V1_Evidence              6.7%  -1.4%   -4.5%   0.5%   1.4%
allg:Evidence_param     -3.6%   2.9%    2.9%  -0.2%  -1.5%
allg:Fixed              -4.0%   3.0%    2.4%  -0.9%  -1.7%
allg:Pooled             -4.3%   3.4%    2.8%  -0.9%  -1.6%
allg:Recent              4.7%   0.6%   -3.8%  -0.8%  -0.6%
exB:Evidence_param     -17.1%   2.9%   -5.1%  -0.6%  -6.1%
exB:Fixed              -17.4%   3.7%   -5.1%  -1.8%  -6.3%
exB:Pooled             -17.5%   4.3%   -5.0%  -2.1%  -6.3%
exB:Recent             -10.4%  -6.0%   -6.8%   2.3%  -5.2%
exM:Evidence_param     -17.1%   2.9%   -5.1%  -0.6%  -6.1%
exM:Fixed              -17.4%   3.7%   -5.1%  -1.8%  -6.3%
exM:Pooled             -17.5%   4.3%   -5.0%  -2.1%  -6.3%
exM:Recent             -10.4%  -6.0%   -6.8%   2.3%  -5.2%
exR:Evidence_param     -16.7%   1.7%   -9.2%  -3.7%  -7.1%
exR:Fixed              -16.9%   1.9%   -9.7%  -4.6%  -7.2%
exR:Pooled             -17.0%   2.3%   -9.8%  -4.7%  -7.2%
exR:Recent             -10.1%  -4.5%   -8.7%  -2.3%  -6.0%
season:Evidence_param  -16.1%   2.8%   -3.7%  -0.8%  -6.3%
season:Fixed           -16.3%   3.6%   -3.6%  -1.9%  -6.5%
season:Pooled          -16.5%   4.2%   -3.5%  -2.2%  -6.5%
season:Recent           -9.8%  -6.0%   -5.0%   1.6%  -5.7%
shift:Evidence_param     3.4%   0.7%   -3.1%  -0.9%  -1.1%
shift:Fixed              2.3%   0.6%   -2.3%  -1.2%  -1.4%
shift:Pooled             2.2%   0.5%   -2.4%  -1.3%  -1.5%
shift:Recent             4.7%   0.6%   -3.8%  -0.8%  -0.6%
sty:Evidence_param     -12.9%  -4.8%   -6.4%  -1.3%  -5.3%
sty:Fixed              -13.5%  -4.9%   -7.0%  -1.7%  -5.6%
sty:Pooled             -13.5%  -5.0%   -7.2%  -1.8%  -5.7%
sty:Recent             -11.9%  -5.2%   -6.4%  -1.2%  -5.1%
sxM:Evidence_param     -11.8%  -5.4%   -6.8%   1.8%  -5.8%
sxM:Fixed              -12.8%  -4.9%   -6.7%   0.8%  -6.2%
sxM:Pooled             -12.9%  -4.9%   -6.7%   0.6%  -6.3%
sxM:Recent             -10.4%  -6.0%   -6.8%   2.3%  -5.2%
sxR:Evidence_param     -11.5%  -4.2%   -9.0%  -2.7%  -6.5%
sxR:Fixed              -12.5%  -4.8%   -9.8%  -3.5%  -7.2%
sxR:Pooled             -12.6%  -5.0%  -10.0%  -3.6%  -7.3%
sxR:Recent             -10.1%  -4.5%   -8.7%  -2.3%  -6.0%
ty:Evidence_param      -17.6%   1.9%   -6.9%  -2.7%  -6.1%
ty:Fixed               -17.9%   2.1%   -7.5%  -3.7%  -6.3%
ty:Pooled              -17.9%   2.6%   -7.6%  -3.8%  -6.3%
ty:Recent              -11.9%  -5.2%   -6.4%  -1.2%  -5.1%
```

## 6 个月退市 O/E（2024、2025 年合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 1.66  1.40  1.53  1.83  2.32
B-native               1.63  1.39  1.51  1.79  2.29
V1_Evidence            1.14  0.98  1.11  1.33  1.69
allg:Evidence_param    1.43  1.24  1.36  1.59  2.05
allg:Fixed             1.58  1.34  1.46  1.74  2.22
allg:Pooled            1.64  1.39  1.51  1.80  2.30
allg:Recent            1.00  0.88  0.99  1.17  1.50
exB:Evidence_param     0.92  1.55  4.35  1.42  2.14
exB:Fixed              0.98  1.60  4.71  1.53  2.27
exB:Pooled             1.02  1.65  4.87  1.59  2.35
exB:Recent             0.63  1.06  3.22  1.07  1.56
exM:Evidence_param     0.92  1.55  4.35  1.42  2.14
exM:Fixed              0.98  1.60  4.71  1.53  2.27
exM:Pooled             1.02  1.65  4.87  1.59  2.35
exM:Recent             0.63  1.06  3.22  1.07  1.56
exR:Evidence_param     1.57  1.23  1.28  1.56  2.05
exR:Fixed              1.76  1.33  1.37  1.71  2.22
exR:Pooled             1.83  1.39  1.42  1.77  2.30
exR:Recent             1.07  0.88  0.95  1.16  1.50
season:Evidence_param  0.91  1.65  5.02  1.41  2.16
season:Fixed           0.97  1.70  5.42  1.52  2.29
season:Pooled          1.01  1.75  5.61  1.58  2.37
season:Recent          0.62  1.12  3.69  1.07  1.57
shift:Evidence_param   1.01  0.88  0.98  1.17  1.50
shift:Fixed            1.06  0.90  1.01  1.22  1.55
shift:Pooled           1.06  0.90  1.01  1.22  1.55
shift:Recent           1.00  0.88  0.99  1.17  1.50
sty:Evidence_param     0.75  0.70  1.40  1.44  1.52
sty:Fixed              0.80  0.71  1.41  1.48  1.56
sty:Pooled             0.80  0.72  1.41  1.49  1.57
sty:Recent             0.74  0.70  1.39  1.44  1.51
sxM:Evidence_param     0.65  1.05  3.22  1.07  1.56
sxM:Fixed              0.67  1.01  3.29  1.12  1.60
sxM:Pooled             0.67  1.00  3.30  1.13  1.60
sxM:Recent             0.63  1.06  3.22  1.07  1.56
sxR:Evidence_param     1.08  0.87  0.95  1.16  1.50
sxR:Fixed              1.15  0.90  0.96  1.20  1.55
sxR:Pooled             1.15  0.90  0.96  1.20  1.55
sxR:Recent             1.07  0.88  0.95  1.16  1.50
ty:Evidence_param      1.07  0.99  1.85  1.87  2.05
ty:Fixed               1.17  1.06  2.08  2.12  2.25
ty:Pooled              1.21  1.10  2.18  2.20  2.33
ty:Recent              0.74  0.70  1.39  1.44  1.51
```

## 6 个月恢复 O/E（2024、2025 年合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 1.57  1.08  0.03  0.34  0.76
B-native               1.54  1.07  0.03  0.33  0.75
V1_Evidence            2.17  1.54  0.05  0.50  1.10
allg:Evidence_param    1.61  1.12  0.03  0.34  0.78
allg:Fixed             1.57  1.09  0.03  0.34  0.76
allg:Pooled            1.55  1.07  0.03  0.33  0.75
allg:Recent            2.31  1.66  0.05  0.52  1.16
exB:Evidence_param     1.15  0.71  0.06  0.59  0.78
exB:Fixed              1.12  0.70  0.06  0.58  0.76
exB:Pooled             1.11  0.70  0.06  0.57  0.75
exB:Recent             1.64  0.97  0.09  0.90  1.10
exM:Evidence_param     1.15  0.71  0.06  0.59  0.78
exM:Fixed              1.12  0.70  0.06  0.58  0.76
exM:Pooled             1.11  0.70  0.06  0.57  0.75
exM:Recent             1.64  0.97  0.09  0.90  1.10
exR:Evidence_param     1.13  0.74  0.06  0.58  0.78
exR:Fixed              1.10  0.72  0.06  0.57  0.76
exR:Pooled             1.09  0.71  0.06  0.56  0.75
exR:Recent             1.60  1.02  0.09  0.88  1.11
season:Evidence_param  1.13  0.71  0.06  0.57  0.77
season:Fixed           1.11  0.70  0.06  0.57  0.76
season:Pooled          1.09  0.69  0.06  0.56  0.75
season:Recent          1.61  0.96  0.09  0.87  1.09
shift:Evidence_param   2.20  1.56  0.04  0.48  1.08
shift:Fixed            2.07  1.44  0.04  0.45  1.01
shift:Pooled           2.06  1.43  0.04  0.44  1.00
shift:Recent           2.31  1.66  0.05  0.52  1.16
sty:Evidence_param     1.56  0.98  0.09  0.84  1.07
sty:Fixed              1.48  0.95  0.08  0.79  1.03
sty:Pooled             1.48  0.95  0.08  0.79  1.03
sty:Recent             1.64  1.02  0.09  0.88  1.12
sxM:Evidence_param     1.55  0.94  0.08  0.85  1.05
sxM:Fixed              1.48  0.92  0.08  0.81  1.01
sxM:Pooled             1.47  0.92  0.08  0.81  1.01
sxM:Recent             1.64  0.97  0.09  0.90  1.10
sxR:Evidence_param     1.51  0.98  0.09  0.83  1.06
sxR:Fixed              1.44  0.95  0.08  0.78  1.02
sxR:Pooled             1.44  0.95  0.08  0.78  1.02
sxR:Recent             1.60  1.02  0.09  0.88  1.11
ty:Evidence_param      1.16  0.74  0.06  0.59  0.79
ty:Fixed               1.12  0.72  0.06  0.57  0.77
ty:Pooled              1.11  0.71  0.06  0.56  0.76
ty:Recent              1.64  1.02  0.09  0.88  1.12
```

## 12 个月联合 IBS（2024、2025 年合并，公司等权）

```
phase                     0-3     3-6     6-9    9-12     all
method                                                       
B-grid                 0.4201  0.3564  0.3651  0.3815  0.4307
B-native               0.4281  0.3573  0.3719  0.3946  0.4349
V1_Evidence            0.4020  0.3721  0.3550  0.3510  0.4192
allg:Evidence_param    0.4307  0.3580  0.3704  0.3944  0.4340
allg:Fixed             0.4268  0.3573  0.3706  0.3926  0.4336
allg:Pooled            0.4280  0.3574  0.3720  0.3947  0.4351
allg:Recent            0.4085  0.3733  0.3556  0.3557  0.4157
exB:Evidence_param     0.4236  0.3466  0.3605  0.3640  0.4151
exB:Fixed              0.4170  0.3488  0.3628  0.3617  0.4156
exB:Pooled             0.4171  0.3498  0.3638  0.3619  0.4163
exB:Recent             0.4050  0.3433  0.3474  0.3491  0.4026
exM:Evidence_param     0.4236  0.3466  0.3605  0.3640  0.4151
exM:Fixed              0.4170  0.3488  0.3628  0.3617  0.4156
exM:Pooled             0.4171  0.3498  0.3638  0.3619  0.4163
exM:Recent             0.4050  0.3433  0.3474  0.3491  0.4026
exR:Evidence_param     0.4086  0.3480  0.3510  0.3525  0.4092
exR:Fixed              0.4057  0.3486  0.3518  0.3509  0.4092
exR:Pooled             0.4076  0.3491  0.3523  0.3516  0.4100
exR:Recent             0.3777  0.3552  0.3462  0.3347  0.3996
season:Evidence_param  0.4357  0.3442  0.3606  0.3627  0.4131
season:Fixed           0.4293  0.3462  0.3629  0.3605  0.4136
season:Pooled          0.4298  0.3472  0.3639  0.3608  0.4144
season:Recent          0.4100  0.3413  0.3484  0.3468  0.3998
shift:Evidence_param   0.4111  0.3726  0.3581  0.3592  0.4174
shift:Fixed            0.4138  0.3717  0.3606  0.3629  0.4193
shift:Pooled           0.4138  0.3714  0.3607  0.3630  0.4193
shift:Recent           0.4085  0.3733  0.3556  0.3557  0.4157
sty:Evidence_param     0.3750  0.3517  0.3524  0.3397  0.4078
sty:Fixed              0.3821  0.3513  0.3517  0.3403  0.4078
sty:Pooled             0.3825  0.3510  0.3514  0.3401  0.4076
sty:Recent             0.3672  0.3533  0.3523  0.3380  0.4071
sxM:Evidence_param     0.4106  0.3429  0.3485  0.3500  0.4032
sxM:Fixed              0.4092  0.3439  0.3493  0.3481  0.4028
sxM:Pooled             0.4082  0.3441  0.3494  0.3475  0.4026
sxM:Recent             0.4050  0.3433  0.3474  0.3491  0.4026
sxR:Evidence_param     0.3857  0.3534  0.3462  0.3369  0.4005
sxR:Fixed              0.3891  0.3513  0.3452  0.3367  0.3996
sxR:Pooled             0.3893  0.3510  0.3450  0.3366  0.3994
sxR:Recent             0.3777  0.3552  0.3462  0.3347  0.3996
ty:Evidence_param      0.4033  0.3480  0.3576  0.3571  0.4161
ty:Fixed               0.4000  0.3483  0.3582  0.3556  0.4161
ty:Pooled              0.4021  0.3488  0.3587  0.3565  0.4169
ty:Recent              0.3672  0.3533  0.3523  0.3380  0.4071
```

## 12 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                     0-3    3-6    6-9    9-12    all
method                                                    
B-native                 1.9%   0.3%   1.9%    3.5%   1.0%
V1_Evidence             -4.3%   4.4%  -2.8%   -8.0%  -2.7%
allg:Evidence_param      2.5%   0.5%   1.5%    3.4%   0.8%
allg:Fixed               1.6%   0.2%   1.5%    2.9%   0.7%
allg:Pooled              1.9%   0.3%   1.9%    3.5%   1.0%
allg:Recent             -2.8%   4.7%  -2.6%   -6.8%  -3.5%
exB:Evidence_param       0.8%  -2.7%  -1.3%   -4.6%  -3.6%
exB:Fixed               -0.8%  -2.1%  -0.6%   -5.2%  -3.5%
exB:Pooled              -0.7%  -1.9%  -0.3%   -5.1%  -3.3%
exB:Recent              -3.6%  -3.7%  -4.8%   -8.5%  -6.5%
exM:Evidence_param       0.8%  -2.7%  -1.3%   -4.6%  -3.6%
exM:Fixed               -0.8%  -2.1%  -0.6%   -5.2%  -3.5%
exM:Pooled              -0.7%  -1.9%  -0.3%   -5.1%  -3.3%
exM:Recent              -3.6%  -3.7%  -4.8%   -8.5%  -6.5%
exR:Evidence_param      -2.7%  -2.4%  -3.8%   -7.6%  -5.0%
exR:Fixed               -3.4%  -2.2%  -3.6%   -8.0%  -5.0%
exR:Pooled              -3.0%  -2.1%  -3.5%   -7.8%  -4.8%
exR:Recent             -10.1%  -0.3%  -5.2%  -12.3%  -7.2%
season:Evidence_param    3.7%  -3.4%  -1.2%   -4.9%  -4.1%
season:Fixed             2.2%  -2.8%  -0.6%   -5.5%  -4.0%
season:Pooled            2.3%  -2.6%  -0.3%   -5.4%  -3.8%
season:Recent           -2.4%  -4.2%  -4.6%   -9.1%  -7.2%
shift:Evidence_param    -2.2%   4.6%  -1.9%   -5.8%  -3.1%
shift:Fixed             -1.5%   4.3%  -1.2%   -4.9%  -2.6%
shift:Pooled            -1.5%   4.2%  -1.2%   -4.8%  -2.6%
shift:Recent            -2.8%   4.7%  -2.6%   -6.8%  -3.5%
sty:Evidence_param     -10.7%  -1.3%  -3.5%  -10.9%  -5.3%
sty:Fixed               -9.1%  -1.4%  -3.7%  -10.8%  -5.3%
sty:Pooled              -9.0%  -1.5%  -3.7%  -10.8%  -5.3%
sty:Recent             -12.6%  -0.9%  -3.5%  -11.4%  -5.5%
sxM:Evidence_param      -2.3%  -3.8%  -4.5%   -8.2%  -6.4%
sxM:Fixed               -2.6%  -3.5%  -4.3%   -8.7%  -6.5%
sxM:Pooled              -2.8%  -3.4%  -4.3%   -8.9%  -6.5%
sxM:Recent              -3.6%  -3.7%  -4.8%   -8.5%  -6.5%
sxR:Evidence_param      -8.2%  -0.8%  -5.2%  -11.7%  -7.0%
sxR:Fixed               -7.4%  -1.4%  -5.4%  -11.7%  -7.2%
sxR:Pooled              -7.4%  -1.5%  -5.5%  -11.8%  -7.3%
sxR:Recent             -10.1%  -0.3%  -5.2%  -12.3%  -7.2%
ty:Evidence_param       -4.0%  -2.4%  -2.1%   -6.4%  -3.4%
ty:Fixed                -4.8%  -2.3%  -1.9%   -6.8%  -3.4%
ty:Pooled               -4.3%  -2.1%  -1.8%   -6.5%  -3.2%
ty:Recent              -12.6%  -0.9%  -3.5%  -11.4%  -5.5%
```

## 12 个月退市 O/E（2024、2025 年合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 1.16  1.04  1.46  1.60  1.70
B-native               1.15  1.03  1.45  1.58  1.68
V1_Evidence            0.81  0.73  1.06  1.17  1.24
allg:Evidence_param    1.02  0.94  1.32  1.44  1.54
allg:Fixed             1.11  0.99  1.40  1.53  1.63
allg:Pooled            1.15  1.03  1.45  1.58  1.68
allg:Recent            0.70  0.64  0.92  1.02  1.08
exB:Evidence_param     0.92  1.12  1.48  1.35  1.58
exB:Fixed              0.99  1.15  1.53  1.42  1.65
exB:Pooled             1.03  1.18  1.57  1.47  1.69
exB:Recent             0.65  0.79  1.07  1.00  1.16
exM:Evidence_param     0.92  1.12  1.48  1.35  1.58
exM:Fixed              0.99  1.15  1.53  1.42  1.65
exM:Pooled             1.03  1.18  1.57  1.47  1.69
exM:Recent             0.65  0.79  1.07  1.00  1.16
exR:Evidence_param     1.05  0.97  1.28  1.34  1.48
exR:Fixed              1.14  1.03  1.35  1.42  1.57
exR:Pooled             1.18  1.07  1.39  1.47  1.62
exR:Recent             0.70  0.66  0.91  0.97  1.06
season:Evidence_param  0.94  1.13  1.51  1.36  1.60
season:Fixed           1.02  1.16  1.56  1.44  1.66
season:Pooled          1.06  1.19  1.60  1.48  1.71
season:Recent          0.66  0.79  1.09  1.01  1.17
shift:Evidence_param   0.72  0.65  0.93  1.04  1.10
shift:Fixed            0.73  0.65  0.93  1.04  1.10
shift:Pooled           0.73  0.64  0.93  1.04  1.10
shift:Recent           0.70  0.64  0.92  1.02  1.08
sty:Evidence_param     0.82  0.65  0.94  1.10  1.14
sty:Fixed              0.83  0.65  0.93  1.09  1.13
sty:Pooled             0.83  0.65  0.92  1.08  1.12
sty:Recent             0.81  0.66  0.94  1.11  1.14
sxM:Evidence_param     0.67  0.77  1.06  1.01  1.15
sxM:Fixed              0.70  0.72  1.00  1.01  1.13
sxM:Pooled             0.70  0.71  0.99  1.01  1.12
sxM:Recent             0.65  0.79  1.07  1.00  1.16
sxR:Evidence_param     0.72  0.66  0.91  0.98  1.07
sxR:Fixed              0.74  0.66  0.90  0.98  1.06
sxR:Pooled             0.74  0.66  0.90  0.97  1.06
sxR:Recent             0.70  0.66  0.91  0.97  1.06
ty:Evidence_param      1.12  0.92  1.27  1.45  1.52
ty:Fixed               1.23  0.97  1.35  1.56  1.62
ty:Pooled              1.27  1.00  1.38  1.60  1.67
ty:Recent              0.81  0.66  0.94  1.11  1.14
```

## 12 个月恢复 O/E（2024、2025 年合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 0.42  0.97  0.88  0.60  0.73
B-native               0.41  0.95  0.87  0.59  0.72
V1_Evidence            0.52  1.15  1.06  0.74  0.88
allg:Evidence_param    0.43  0.98  0.90  0.62  0.75
allg:Fixed             0.42  0.97  0.88  0.60  0.73
allg:Pooled            0.42  0.96  0.87  0.60  0.72
allg:Recent            0.54  1.18  1.09  0.76  0.91
exB:Evidence_param     0.47  0.96  0.87  0.63  0.75
exB:Fixed              0.46  0.95  0.86  0.61  0.73
exB:Pooled             0.45  0.94  0.85  0.60  0.72
exB:Recent             0.63  1.19  1.07  0.78  0.92
exM:Evidence_param     0.47  0.96  0.87  0.63  0.75
exM:Fixed              0.46  0.95  0.86  0.61  0.73
exM:Pooled             0.45  0.94  0.85  0.60  0.72
exM:Recent             0.63  1.19  1.07  0.78  0.92
exR:Evidence_param     0.46  1.00  0.92  0.64  0.77
exR:Fixed              0.45  0.97  0.89  0.62  0.75
exR:Pooled             0.44  0.96  0.89  0.61  0.74
exR:Recent             0.60  1.25  1.14  0.80  0.96
season:Evidence_param  0.48  0.95  0.87  0.63  0.74
season:Fixed           0.46  0.94  0.86  0.61  0.73
season:Pooled          0.46  0.93  0.85  0.61  0.72
season:Recent          0.63  1.17  1.06  0.78  0.92
shift:Evidence_param   0.54  1.20  1.10  0.77  0.92
shift:Fixed            0.53  1.22  1.11  0.76  0.92
shift:Pooled           0.53  1.22  1.11  0.76  0.92
shift:Recent           0.54  1.18  1.09  0.76  0.91
sty:Evidence_param     0.60  1.25  1.12  0.76  0.94
sty:Fixed              0.58  1.25  1.13  0.77  0.94
sty:Pooled             0.58  1.26  1.13  0.77  0.94
sty:Recent             0.60  1.26  1.12  0.76  0.94
sxM:Evidence_param     0.62  1.19  1.07  0.79  0.93
sxM:Fixed              0.59  1.20  1.08  0.78  0.93
sxM:Pooled             0.59  1.20  1.09  0.78  0.93
sxM:Recent             0.63  1.19  1.07  0.78  0.92
sxR:Evidence_param     0.60  1.24  1.14  0.81  0.96
sxR:Fixed              0.58  1.24  1.15  0.80  0.96
sxR:Pooled             0.57  1.24  1.15  0.81  0.96
sxR:Recent             0.60  1.25  1.14  0.80  0.96
ty:Evidence_param      0.46  1.00  0.91  0.62  0.76
ty:Fixed               0.45  0.98  0.88  0.60  0.74
ty:Pooled              0.44  0.97  0.88  0.59  0.73
ty:Recent              0.60  1.26  1.12  0.76  0.94
```

## 18 个月联合 IBS（2024、2025 年合并，公司等权）

```
phase                     0-3     3-6     6-9    9-12     all
method                                                       
B-grid                 0.4789  0.4705  0.5548  0.4575  0.4844
B-native               0.4867  0.4697  0.5549  0.4699  0.4937
V1_Evidence            0.4598  0.4686  0.5331  0.4255  0.4571
allg:Evidence_param    0.4872  0.4691  0.5515  0.4686  0.4925
allg:Fixed             0.4852  0.4692  0.5533  0.4678  0.4917
allg:Pooled            0.4865  0.4697  0.5550  0.4698  0.4936
allg:Recent            0.4677  0.4664  0.5193  0.4318  0.4598
exB:Evidence_param     0.4875  0.4600  0.5670  0.4703  0.5021
exB:Fixed              0.4836  0.4607  0.5690  0.4675  0.4992
exB:Pooled             0.4838  0.4617  0.5704  0.4675  0.4993
exB:Recent             0.4740  0.4441  0.5385  0.4553  0.4849
exM:Evidence_param     0.4875  0.4600  0.5670  0.4703  0.5021
exM:Fixed              0.4836  0.4607  0.5690  0.4675  0.4992
exM:Pooled             0.4838  0.4617  0.5704  0.4675  0.4993
exM:Recent             0.4740  0.4441  0.5385  0.4553  0.4849
exR:Evidence_param     0.4760  0.4623  0.5397  0.4458  0.4778
exR:Fixed              0.4752  0.4629  0.5423  0.4458  0.4779
exR:Pooled             0.4768  0.4637  0.5437  0.4472  0.4795
exR:Recent             0.4507  0.4494  0.5121  0.4192  0.4487
season:Evidence_param  0.4954  0.4629  0.5708  0.4660  0.4997
season:Fixed           0.4914  0.4636  0.5725  0.4633  0.4970
season:Pooled          0.4918  0.4647  0.5739  0.4633  0.4972
season:Recent          0.4771  0.4440  0.5433  0.4508  0.4814
shift:Evidence_param   0.4700  0.4683  0.5222  0.4344  0.4621
shift:Fixed            0.4744  0.4707  0.5253  0.4386  0.4660
shift:Pooled           0.4745  0.4709  0.5255  0.4389  0.4662
shift:Recent           0.4677  0.4664  0.5193  0.4318  0.4598
sty:Evidence_param     0.4473  0.4494  0.5333  0.4254  0.4576
sty:Fixed              0.4526  0.4541  0.5355  0.4271  0.4596
sty:Pooled             0.4529  0.4544  0.5357  0.4272  0.4597
sty:Recent             0.4424  0.4469  0.5313  0.4234  0.4548
sxM:Evidence_param     0.4776  0.4488  0.5429  0.4567  0.4871
sxM:Fixed              0.4763  0.4518  0.5453  0.4548  0.4853
sxM:Pooled             0.4754  0.4521  0.5457  0.4540  0.4846
sxM:Recent             0.4740  0.4441  0.5385  0.4553  0.4849
sxR:Evidence_param     0.4561  0.4537  0.5150  0.4219  0.4523
sxR:Fixed              0.4583  0.4564  0.5171  0.4227  0.4532
sxR:Pooled             0.4584  0.4566  0.5173  0.4227  0.4533
sxR:Recent             0.4507  0.4494  0.5121  0.4192  0.4487
ty:Evidence_param      0.4724  0.4604  0.5549  0.4522  0.4849
ty:Fixed               0.4712  0.4610  0.5572  0.4520  0.4847
ty:Pooled              0.4730  0.4619  0.5584  0.4536  0.4864
ty:Recent              0.4424  0.4469  0.5313  0.4234  0.4548
```

## 18 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                    0-3    3-6    6-9   9-12    all
method                                                  
B-native                1.6%  -0.2%   0.0%   2.7%   1.9%
V1_Evidence            -4.0%  -0.4%  -3.9%  -7.0%  -5.6%
allg:Evidence_param     1.7%  -0.3%  -0.6%   2.4%   1.7%
allg:Fixed              1.3%  -0.3%  -0.3%   2.2%   1.5%
allg:Pooled             1.6%  -0.2%   0.0%   2.7%   1.9%
allg:Recent            -2.3%  -0.9%  -6.4%  -5.6%  -5.1%
exB:Evidence_param      1.8%  -2.2%   2.2%   2.8%   3.6%
exB:Fixed               1.0%  -2.1%   2.5%   2.2%   3.0%
exB:Pooled              1.0%  -1.9%   2.8%   2.2%   3.1%
exB:Recent             -1.0%  -5.6%  -2.9%  -0.5%   0.1%
exM:Evidence_param      1.8%  -2.2%   2.2%   2.8%   3.6%
exM:Fixed               1.0%  -2.1%   2.5%   2.2%   3.0%
exM:Pooled              1.0%  -1.9%   2.8%   2.2%   3.1%
exM:Recent             -1.0%  -5.6%  -2.9%  -0.5%   0.1%
exR:Evidence_param     -0.6%  -1.7%  -2.7%  -2.6%  -1.4%
exR:Fixed              -0.8%  -1.6%  -2.3%  -2.6%  -1.4%
exR:Pooled             -0.4%  -1.4%  -2.0%  -2.2%  -1.0%
exR:Recent             -5.9%  -4.5%  -7.7%  -8.4%  -7.4%
season:Evidence_param   3.4%  -1.6%   2.9%   1.8%   3.2%
season:Fixed            2.6%  -1.5%   3.2%   1.3%   2.6%
season:Pooled           2.7%  -1.2%   3.4%   1.3%   2.6%
season:Recent          -0.4%  -5.6%  -2.1%  -1.5%  -0.6%
shift:Evidence_param   -1.8%  -0.5%  -5.9%  -5.1%  -4.6%
shift:Fixed            -0.9%   0.0%  -5.3%  -4.1%  -3.8%
shift:Pooled           -0.9%   0.1%  -5.3%  -4.1%  -3.8%
shift:Recent           -2.3%  -0.9%  -6.4%  -5.6%  -5.1%
sty:Evidence_param     -6.6%  -4.5%  -3.9%  -7.0%  -5.5%
sty:Fixed              -5.5%  -3.5%  -3.5%  -6.7%  -5.1%
sty:Pooled             -5.4%  -3.4%  -3.4%  -6.6%  -5.1%
sty:Recent             -7.6%  -5.0%  -4.2%  -7.5%  -6.1%
sxM:Evidence_param     -0.3%  -4.6%  -2.2%  -0.2%   0.6%
sxM:Fixed              -0.5%  -4.0%  -1.7%  -0.6%   0.2%
sxM:Pooled             -0.7%  -3.9%  -1.7%  -0.8%   0.0%
sxM:Recent             -1.0%  -5.6%  -2.9%  -0.5%   0.1%
sxR:Evidence_param     -4.8%  -3.6%  -7.2%  -7.8%  -6.6%
sxR:Fixed              -4.3%  -3.0%  -6.8%  -7.6%  -6.4%
sxR:Pooled             -4.3%  -2.9%  -6.8%  -7.6%  -6.4%
sxR:Recent             -5.9%  -4.5%  -7.7%  -8.4%  -7.4%
ty:Evidence_param      -1.4%  -2.1%   0.0%  -1.2%   0.1%
ty:Fixed               -1.6%  -2.0%   0.4%  -1.2%   0.1%
ty:Pooled              -1.2%  -1.8%   0.6%  -0.9%   0.4%
ty:Recent              -7.6%  -5.0%  -4.2%  -7.5%  -6.1%
```

## 18 个月退市 O/E（2024、2025 年合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 1.12  1.18  1.97  1.44  1.46
B-native               1.12  1.18  1.96  1.43  1.45
V1_Evidence            0.83  1.06  1.77  1.10  1.11
allg:Evidence_param    1.01  1.15  1.91  1.31  1.33
allg:Fixed             1.08  1.16  1.93  1.39  1.41
allg:Pooled            1.12  1.18  1.96  1.43  1.45
allg:Recent            0.72  0.86  1.45  0.97  0.98
exB:Evidence_param     0.86  1.22  2.25  1.14  1.17
exB:Fixed              0.91  1.23  2.29  1.19  1.24
exB:Pooled             0.94  1.25  2.33  1.23  1.27
exB:Recent             0.64  0.95  1.67  0.87  0.89
exM:Evidence_param     0.86  1.22  2.25  1.14  1.17
exM:Fixed              0.91  1.23  2.29  1.19  1.24
exM:Pooled             0.94  1.25  2.33  1.23  1.27
exM:Recent             0.64  0.95  1.67  0.87  0.89
exR:Evidence_param     1.04  1.19  1.81  1.25  1.30
exR:Fixed              1.12  1.21  1.84  1.33  1.38
exR:Pooled             1.16  1.22  1.86  1.36  1.42
exR:Recent             0.72  0.86  1.39  0.93  0.96
season:Evidence_param  0.88  1.24  2.33  1.15  1.19
season:Fixed           0.93  1.25  2.37  1.21  1.26
season:Pooled          0.96  1.27  2.40  1.24  1.29
season:Recent          0.65  0.96  1.72  0.87  0.90
shift:Evidence_param   0.71  0.84  1.43  0.95  0.96
shift:Fixed            0.70  0.84  1.43  0.93  0.94
shift:Pooled           0.70  0.84  1.43  0.92  0.93
shift:Recent           0.72  0.86  1.45  0.97  0.98
sty:Evidence_param     0.70  0.85  1.61  1.00  1.00
sty:Fixed              0.68  0.81  1.60  0.97  0.97
sty:Pooled             0.68  0.81  1.60  0.96  0.96
sty:Recent             0.72  0.92  1.61  1.01  1.02
sxM:Evidence_param     0.62  0.87  1.69  0.86  0.87
sxM:Fixed              0.61  0.86  1.70  0.84  0.86
sxM:Pooled             0.61  0.86  1.70  0.84  0.86
sxM:Recent             0.64  0.95  1.67  0.87  0.89
sxR:Evidence_param     0.72  0.86  1.37  0.91  0.94
sxR:Fixed              0.71  0.86  1.36  0.89  0.91
sxR:Pooled             0.71  0.86  1.36  0.89  0.91
sxR:Recent             0.72  0.86  1.39  0.93  0.96
ty:Evidence_param      0.97  1.13  2.08  1.31  1.33
ty:Fixed               1.04  1.14  2.11  1.40  1.41
ty:Pooled              1.07  1.16  2.14  1.43  1.45
ty:Recent              0.72  0.92  1.61  1.01  1.02
```

## 18 个月恢复 O/E（2024、2025 年合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 0.91  0.91  0.68  0.74  0.75
B-native               0.91  0.91  0.68  0.74  0.75
V1_Evidence            1.06  0.99  0.75  0.86  0.88
allg:Evidence_param    0.93  0.91  0.68  0.76  0.77
allg:Fixed             0.91  0.91  0.68  0.74  0.76
allg:Pooled            0.91  0.91  0.68  0.74  0.75
allg:Recent            1.07  0.99  0.75  0.87  0.88
exB:Evidence_param     0.92  0.86  0.73  0.80  0.80
exB:Fixed              0.90  0.86  0.72  0.78  0.78
exB:Pooled             0.90  0.86  0.72  0.77  0.77
exB:Recent             1.03  0.92  0.80  0.90  0.90
exM:Evidence_param     0.92  0.86  0.73  0.80  0.80
exM:Fixed              0.90  0.86  0.72  0.78  0.78
exM:Pooled             0.90  0.86  0.72  0.77  0.77
exM:Recent             1.03  0.92  0.80  0.90  0.90
exR:Evidence_param     0.90  0.87  0.76  0.79  0.78
exR:Fixed              0.88  0.87  0.75  0.77  0.77
exR:Pooled             0.87  0.87  0.74  0.76  0.76
exR:Recent             1.01  0.94  0.83  0.89  0.89
season:Evidence_param  0.91  0.85  0.73  0.79  0.79
season:Fixed           0.89  0.85  0.72  0.78  0.77
season:Pooled          0.88  0.84  0.72  0.77  0.77
season:Recent          1.01  0.91  0.79  0.89  0.89
shift:Evidence_param   1.10  1.03  0.78  0.89  0.91
shift:Fixed            1.12  1.05  0.80  0.92  0.94
shift:Pooled           1.13  1.05  0.80  0.92  0.94
shift:Recent           1.07  0.99  0.75  0.87  0.88
sty:Evidence_param     1.03  0.97  0.84  0.88  0.88
sty:Fixed              1.08  1.02  0.87  0.94  0.94
sty:Pooled             1.09  1.02  0.87  0.94  0.95
sty:Recent             0.99  0.94  0.81  0.85  0.86
sxM:Evidence_param     1.08  0.98  0.84  0.94  0.93
sxM:Fixed              1.12  1.00  0.86  0.98  0.97
sxM:Pooled             1.12  1.01  0.86  0.98  0.98
sxM:Recent             1.03  0.92  0.80  0.90  0.90
sxR:Evidence_param     1.05  0.99  0.87  0.93  0.92
sxR:Fixed              1.09  1.02  0.89  0.97  0.97
sxR:Pooled             1.09  1.02  0.90  0.98  0.97
sxR:Recent             1.01  0.94  0.83  0.89  0.89
ty:Evidence_param      0.90  0.87  0.74  0.77  0.77
ty:Fixed               0.88  0.87  0.74  0.75  0.76
ty:Pooled              0.87  0.87  0.73  0.75  0.75
ty:Recent              0.99  0.94  0.81  0.85  0.86
```

## 24 个月联合 IBS（2024、2025 年合并，公司等权）

```
phase                     0-3     3-6     6-9    9-12     all
method                                                       
B-grid                 0.5662  0.4564  0.5764  0.6024  0.6136
B-native               0.5786  0.4575  0.5767  0.6056  0.6138
V1_Evidence            0.5251  0.4500  0.5537  0.5680  0.5851
allg:Evidence_param    0.5729  0.4569  0.5731  0.6002  0.6085
allg:Fixed             0.5767  0.4570  0.5750  0.6035  0.6117
allg:Pooled            0.5786  0.4575  0.5767  0.6058  0.6140
allg:Recent            0.5189  0.4504  0.5404  0.5528  0.5650
exB:Evidence_param     0.5519  0.4499  0.5867  0.5825  0.6007
exB:Fixed              0.5566  0.4505  0.5889  0.5858  0.6040
exB:Pooled             0.5585  0.4513  0.5904  0.5877  0.6060
exB:Recent             0.5029  0.4368  0.5557  0.5448  0.5615
exM:Evidence_param     0.5519  0.4499  0.5867  0.5825  0.6007
exM:Fixed              0.5566  0.4505  0.5889  0.5858  0.6040
exM:Pooled             0.5585  0.4513  0.5904  0.5877  0.6060
exM:Recent             0.5029  0.4368  0.5557  0.5448  0.5615
exR:Evidence_param     0.5652  0.4515  0.5597  0.5720  0.5908
exR:Fixed              0.5710  0.4520  0.5623  0.5760  0.5948
exR:Pooled             0.5730  0.4527  0.5638  0.5779  0.5968
exR:Recent             0.5111  0.4424  0.5314  0.5349  0.5528
season:Evidence_param  0.5644  0.4516  0.5907  0.5815  0.5994
season:Fixed           0.5687  0.4524  0.5927  0.5846  0.6026
season:Pooled          0.5705  0.4532  0.5942  0.5865  0.6046
season:Recent          0.5142  0.4377  0.5609  0.5438  0.5601
shift:Evidence_param   0.5182  0.4533  0.5406  0.5517  0.5644
shift:Fixed            0.5210  0.4561  0.5427  0.5524  0.5654
shift:Pooled           0.5211  0.4563  0.5429  0.5525  0.5656
shift:Recent           0.5189  0.4504  0.5404  0.5528  0.5650
sty:Evidence_param     0.5102  0.4433  0.5502  0.5516  0.5731
sty:Fixed              0.5105  0.4476  0.5520  0.5516  0.5738
sty:Pooled             0.5106  0.4478  0.5522  0.5517  0.5739
sty:Recent             0.5113  0.4406  0.5499  0.5545  0.5744
sxM:Evidence_param     0.5049  0.4421  0.5584  0.5434  0.5619
sxM:Fixed              0.5055  0.4442  0.5604  0.5441  0.5631
sxM:Pooled             0.5057  0.4445  0.5607  0.5443  0.5633
sxM:Recent             0.5029  0.4368  0.5557  0.5448  0.5615
sxR:Evidence_param     0.5103  0.4467  0.5320  0.5330  0.5526
sxR:Fixed              0.5115  0.4488  0.5338  0.5327  0.5527
sxR:Pooled             0.5116  0.4491  0.5339  0.5327  0.5528
sxR:Recent             0.5111  0.4424  0.5314  0.5349  0.5528
ty:Evidence_param      0.5625  0.4506  0.5755  0.5878  0.6074
ty:Fixed               0.5670  0.4511  0.5779  0.5916  0.6110
ty:Pooled              0.5690  0.4517  0.5792  0.5934  0.6128
ty:Recent              0.5113  0.4406  0.5499  0.5545  0.5744
```

## 24 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                     0-3    3-6    6-9    9-12     all
method                                                     
B-native                 2.2%   0.3%   0.1%    0.5%    0.0%
V1_Evidence             -7.2%  -1.4%  -3.9%   -5.7%   -4.7%
allg:Evidence_param      1.2%   0.1%  -0.6%   -0.4%   -0.8%
allg:Fixed               1.9%   0.1%  -0.2%    0.2%   -0.3%
allg:Pooled              2.2%   0.2%   0.1%    0.6%    0.1%
allg:Recent             -8.4%  -1.3%  -6.2%   -8.2%   -7.9%
exB:Evidence_param      -2.5%  -1.4%   1.8%   -3.3%   -2.1%
exB:Fixed               -1.7%  -1.3%   2.2%   -2.7%   -1.6%
exB:Pooled              -1.4%  -1.1%   2.4%   -2.4%   -1.2%
exB:Recent             -11.2%  -4.3%  -3.6%   -9.6%   -8.5%
exM:Evidence_param      -2.5%  -1.4%   1.8%   -3.3%   -2.1%
exM:Fixed               -1.7%  -1.3%   2.2%   -2.7%   -1.6%
exM:Pooled              -1.4%  -1.1%   2.4%   -2.4%   -1.2%
exM:Recent             -11.2%  -4.3%  -3.6%   -9.6%   -8.5%
exR:Evidence_param      -0.2%  -1.1%  -2.9%   -5.0%   -3.7%
exR:Fixed                0.9%  -1.0%  -2.4%   -4.4%   -3.1%
exR:Pooled               1.2%  -0.8%  -2.2%   -4.1%   -2.7%
exR:Recent              -9.7%  -3.1%  -7.8%  -11.2%   -9.9%
season:Evidence_param   -0.3%  -1.0%   2.5%   -3.5%   -2.3%
season:Fixed             0.4%  -0.9%   2.8%   -3.0%   -1.8%
season:Pooled            0.8%  -0.7%   3.1%   -2.6%   -1.5%
season:Recent           -9.2%  -4.1%  -2.7%   -9.7%   -8.7%
shift:Evidence_param    -8.5%  -0.7%  -6.2%   -8.4%   -8.0%
shift:Fixed             -8.0%  -0.1%  -5.8%   -8.3%   -7.9%
shift:Pooled            -8.0%  -0.0%  -5.8%   -8.3%   -7.8%
shift:Recent            -8.4%  -1.3%  -6.2%   -8.2%   -7.9%
sty:Evidence_param      -9.9%  -2.9%  -4.5%   -8.4%   -6.6%
sty:Fixed               -9.8%  -1.9%  -4.2%   -8.4%   -6.5%
sty:Pooled              -9.8%  -1.9%  -4.2%   -8.4%   -6.5%
sty:Recent              -9.7%  -3.5%  -4.6%   -7.9%   -6.4%
sxM:Evidence_param     -10.8%  -3.1%  -3.1%   -9.8%   -8.4%
sxM:Fixed              -10.7%  -2.7%  -2.8%   -9.7%   -8.2%
sxM:Pooled             -10.7%  -2.6%  -2.7%   -9.6%   -8.2%
sxM:Recent             -11.2%  -4.3%  -3.6%   -9.6%   -8.5%
sxR:Evidence_param      -9.9%  -2.1%  -7.7%  -11.5%  -10.0%
sxR:Fixed               -9.7%  -1.7%  -7.4%  -11.6%   -9.9%
sxR:Pooled              -9.6%  -1.6%  -7.4%  -11.6%   -9.9%
sxR:Recent              -9.7%  -3.1%  -7.8%  -11.2%   -9.9%
ty:Evidence_param       -0.6%  -1.3%  -0.1%   -2.4%   -1.0%
ty:Fixed                 0.2%  -1.2%   0.3%   -1.8%   -0.4%
ty:Pooled                0.5%  -1.0%   0.5%   -1.5%   -0.1%
ty:Recent               -9.7%  -3.5%  -4.6%   -7.9%   -6.4%
```

## 24 个月退市 O/E（2024、2025 年合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 2.33  1.06  1.76  2.05  2.08
B-native               2.31  1.05  1.75  2.04  2.07
V1_Evidence            2.13  1.00  1.67  1.94  1.97
allg:Evidence_param    2.23  1.03  1.71  1.98  2.02
allg:Fixed             2.29  1.04  1.73  2.02  2.04
allg:Pooled            2.32  1.05  1.75  2.04  2.07
allg:Recent            1.76  0.82  1.38  1.62  1.64
exB:Evidence_param     1.88  1.07  1.82  1.91  2.00
exB:Fixed              1.94  1.09  1.85  1.95  2.04
exB:Pooled             1.96  1.10  1.87  1.97  2.06
exB:Recent             1.50  0.90  1.53  1.60  1.68
exM:Evidence_param     1.88  1.07  1.82  1.91  2.00
exM:Fixed              1.94  1.09  1.85  1.95  2.04
exM:Pooled             1.96  1.10  1.87  1.97  2.06
exM:Recent             1.50  0.90  1.53  1.60  1.68
exR:Evidence_param     2.21  1.03  1.61  1.83  1.89
exR:Fixed              2.28  1.05  1.64  1.86  1.92
exR:Pooled             2.31  1.06  1.65  1.88  1.94
exR:Recent             1.72  0.81  1.32  1.51  1.56
season:Evidence_param  1.96  1.08  1.87  1.91  2.02
season:Fixed           2.03  1.10  1.90  1.94  2.05
season:Pooled          2.06  1.11  1.92  1.97  2.07
season:Recent          1.55  0.90  1.56  1.59  1.68
shift:Evidence_param   1.66  0.77  1.29  1.52  1.54
shift:Fixed            1.60  0.75  1.27  1.49  1.51
shift:Pooled           1.60  0.75  1.26  1.49  1.51
shift:Recent           1.76  0.82  1.38  1.62  1.64
sty:Evidence_param     1.61  0.78  1.37  1.60  1.61
sty:Fixed              1.57  0.72  1.28  1.53  1.53
sty:Pooled             1.57  0.72  1.28  1.52  1.52
sty:Recent             1.61  0.85  1.49  1.69  1.72
sxM:Evidence_param     1.43  0.79  1.37  1.49  1.55
sxM:Fixed              1.43  0.76  1.33  1.47  1.51
sxM:Pooled             1.43  0.76  1.33  1.47  1.51
sxM:Recent             1.50  0.90  1.53  1.60  1.68
sxR:Evidence_param     1.64  0.76  1.23  1.42  1.45
sxR:Fixed              1.58  0.74  1.20  1.39  1.42
sxR:Pooled             1.58  0.74  1.19  1.39  1.42
sxR:Recent             1.72  0.81  1.32  1.51  1.56
ty:Evidence_param      2.13  1.00  1.73  1.99  2.02
ty:Fixed               2.18  1.02  1.75  2.03  2.05
ty:Pooled              2.21  1.03  1.77  2.05  2.07
ty:Recent              1.61  0.85  1.49  1.69  1.72
```

## 24 个月恢复 O/E（2024、2025 年合并，公司等权）

```
phase                   0-3   3-6   6-9  9-12   all
method                                             
B-grid                 0.55  0.95  0.78  0.62  0.66
B-native               0.55  0.94  0.78  0.62  0.66
V1_Evidence            0.60  1.03  0.86  0.69  0.73
allg:Evidence_param    0.55  0.95  0.78  0.63  0.66
allg:Fixed             0.55  0.95  0.78  0.62  0.66
allg:Pooled            0.55  0.94  0.78  0.62  0.66
allg:Recent            0.60  1.03  0.85  0.69  0.72
exB:Evidence_param     0.58  0.94  0.79  0.64  0.67
exB:Fixed              0.57  0.94  0.78  0.64  0.67
exB:Pooled             0.57  0.94  0.78  0.64  0.67
exB:Recent             0.63  1.02  0.86  0.70  0.74
exM:Evidence_param     0.58  0.94  0.79  0.64  0.67
exM:Fixed              0.57  0.94  0.78  0.64  0.67
exM:Pooled             0.57  0.94  0.78  0.64  0.67
exM:Recent             0.63  1.02  0.86  0.70  0.74
exR:Evidence_param     0.55  0.96  0.82  0.66  0.69
exR:Fixed              0.55  0.96  0.81  0.65  0.68
exR:Pooled             0.55  0.95  0.81  0.65  0.68
exR:Recent             0.61  1.04  0.90  0.72  0.76
season:Evidence_param  0.57  0.94  0.78  0.64  0.67
season:Fixed           0.56  0.94  0.78  0.64  0.67
season:Pooled          0.56  0.93  0.78  0.63  0.66
season:Recent          0.62  1.01  0.85  0.70  0.73
shift:Evidence_param   0.62  1.06  0.88  0.71  0.75
shift:Fixed            0.64  1.09  0.90  0.72  0.76
shift:Pooled           0.64  1.09  0.90  0.72  0.76
shift:Recent           0.60  1.03  0.85  0.69  0.72
sty:Evidence_param     0.63  1.06  0.89  0.71  0.75
sty:Fixed              0.65  1.11  0.93  0.74  0.78
sty:Pooled             0.65  1.12  0.93  0.74  0.79
sty:Recent             0.61  1.03  0.87  0.69  0.73
sxM:Evidence_param     0.66  1.06  0.89  0.73  0.77
sxM:Fixed              0.67  1.09  0.91  0.75  0.78
sxM:Pooled             0.67  1.09  0.91  0.75  0.79
sxM:Recent             0.63  1.02  0.86  0.70  0.74
sxR:Evidence_param     0.63  1.08  0.93  0.75  0.79
sxR:Fixed              0.65  1.11  0.96  0.77  0.81
sxR:Pooled             0.65  1.12  0.96  0.77  0.81
sxR:Recent             0.61  1.04  0.90  0.72  0.76
ty:Evidence_param      0.56  0.96  0.80  0.64  0.67
ty:Fixed               0.55  0.96  0.79  0.63  0.67
ty:Pooled              0.55  0.95  0.79  0.63  0.67
ty:Recent              0.61  1.03  0.87  0.69  0.73
```

