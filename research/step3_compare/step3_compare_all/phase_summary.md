# 按年报相位分层的评分

参照方法：B-grid。相位 = landmark 到下一个 4 月 30 日的月数。公司等权 = 公司内先平均周、再公司等权。

## 预先指定的配对比较（全部年度、全部相位，联合 IBS，负值为前者更好）

```
 months                                      pair  difference relative    CI_low   CI_high  companies
      6                exB:Pooled − season:Pooled    0.000286    0.08% -0.000804  0.001380        134
      6                  exR:Pooled − allg:Pooled   -0.013622   -3.74% -0.023720 -0.002806        134
      6                  exM:Pooled − allg:Pooled   -0.011651    -3.2% -0.023634  0.001793        134
      6                   exM:Pooled − exB:Pooled    0.000000     0.0%  0.000000  0.000000        134
      6                  exR:Recent − allg:Recent   -0.014848   -4.04% -0.023066 -0.006194        134
      6                  exM:Recent − allg:Recent   -0.013553   -3.69% -0.024520 -0.001167        134
      6 sxM:Evidence_param − shift:Evidence_param   -0.013562   -3.71% -0.024774 -0.001207        134
      6 sxR:Evidence_param − shift:Evidence_param   -0.014766   -4.04% -0.022990 -0.005838        134
      6          sxM:Evidence_param − allg:Recent   -0.015283   -4.16% -0.026403 -0.002647        134
      6          sxM:Evidence_param − allg:Pooled   -0.012525   -3.44% -0.022429 -0.001826        134
      6           sxM:Evidence_param − exM:Recent   -0.001731   -0.49% -0.002777 -0.000704        134
      6          sxR:Evidence_param − allg:Recent   -0.016488   -4.49% -0.025174 -0.007638        134
      6           sxR:Evidence_param − exR:Recent   -0.001640   -0.47% -0.002591 -0.000626        134
      6                    ty:Pooled − exM:Pooled    0.000311    0.09% -0.003550  0.003741        134
      6                    ty:Recent − exM:Recent    0.000732    0.21% -0.004307  0.005381        134
      6   sty:Evidence_param − sxM:Evidence_param    0.001724    0.49% -0.003512  0.006474        134
      6          sty:Evidence_param − allg:Recent   -0.013559   -3.69% -0.024252 -0.001889        134
     12                exB:Pooled − season:Pooled    0.001324     0.3%  0.000432  0.002322        134
     12                  exR:Pooled − allg:Pooled   -0.017947   -3.92% -0.027186 -0.009597        134
     12                  exM:Pooled − allg:Pooled   -0.012832    -2.8% -0.025697 -0.001007        134
     12                   exM:Pooled − exB:Pooled    0.000000     0.0%  0.000000  0.000000        134
     12                  exR:Recent − allg:Recent   -0.012549   -2.84% -0.019969 -0.005660        134
     12                  exM:Recent − allg:Recent   -0.009993   -2.26% -0.022487  0.001919        134
     12 sxM:Evidence_param − shift:Evidence_param   -0.010778   -2.44% -0.023354  0.000979        134
     12 sxR:Evidence_param − shift:Evidence_param   -0.013050   -2.95% -0.020712 -0.005844        134
     12          sxM:Evidence_param − allg:Recent   -0.010023   -2.27% -0.022255  0.001561        134
     12          sxM:Evidence_param − allg:Pooled   -0.026193   -5.72% -0.036210 -0.016479        134
     12           sxM:Evidence_param − exM:Recent   -0.000030   -0.01% -0.001212  0.001184        134
     12          sxR:Evidence_param − allg:Recent   -0.012295   -2.78% -0.019911 -0.005309        134
     12           sxR:Evidence_param − exR:Recent    0.000254    0.06% -0.001003  0.001449        134
     12                    ty:Pooled − exM:Pooled    0.000575    0.13% -0.002809  0.003819        134
     12                    ty:Recent − exM:Recent    0.003631    0.84% -0.001201  0.008229        134
     12   sty:Evidence_param − sxM:Evidence_param    0.003725    0.86% -0.001017  0.008434        134
     12          sty:Evidence_param − allg:Recent   -0.006298   -1.43% -0.019187  0.006027        134
     18                exB:Pooled − season:Pooled    0.001271    0.24%  0.000475  0.002123        133
     18                  exR:Pooled − allg:Pooled   -0.009867   -1.91% -0.015389 -0.004598        133
     18                  exM:Pooled − allg:Pooled    0.004994    0.97% -0.003136  0.013101        133
     18                   exM:Pooled − exB:Pooled    0.000000     0.0%  0.000000  0.000000        133
     18                  exR:Recent − allg:Recent   -0.008688   -1.78% -0.012951 -0.004412        133
     18                  exM:Recent − allg:Recent    0.018167    3.72%  0.008429  0.028097        133
     18 sxM:Evidence_param − shift:Evidence_param    0.017777    3.63%  0.008056  0.027390        133
     18 sxR:Evidence_param − shift:Evidence_param   -0.007926   -1.62% -0.012199 -0.003668        133
     18          sxM:Evidence_param − allg:Recent    0.018654    3.82%  0.009726  0.028004        133
     18          sxM:Evidence_param − allg:Pooled   -0.009379   -1.82% -0.023524  0.004107        133
     18           sxM:Evidence_param − exM:Recent    0.000487     0.1% -0.001856  0.002790        133
     18          sxR:Evidence_param − allg:Recent   -0.007048   -1.44% -0.010898 -0.003085        133
     18           sxR:Evidence_param − exR:Recent    0.001640    0.34% -0.000663  0.003833        133
     18                    ty:Pooled − exM:Pooled   -0.009299   -1.78% -0.014809 -0.003745        133
     18                    ty:Recent − exM:Recent   -0.021735   -4.29% -0.031901 -0.012282        133
     18   sty:Evidence_param − sxM:Evidence_param   -0.021383   -4.22% -0.030892 -0.012218        133
     18          sty:Evidence_param − allg:Recent   -0.002729   -0.56% -0.010576  0.006105        133
     24                exB:Pooled − season:Pooled    0.000381    0.06% -0.000411  0.001202         81
     24                  exR:Pooled − allg:Pooled   -0.009527   -1.57% -0.013873 -0.004755         81
     24                  exM:Pooled − allg:Pooled   -0.003132   -0.52% -0.010549  0.005385         81
     24                   exM:Pooled − exB:Pooled    0.000000     0.0%  0.000000  0.000000         81
     24                  exR:Recent − allg:Recent   -0.008432   -1.48% -0.012196 -0.004114         81
     24                  exM:Recent − allg:Recent   -0.002246   -0.39% -0.009566  0.006528         81
     24 sxM:Evidence_param − shift:Evidence_param   -0.002601   -0.46% -0.010254  0.006981         81
     24 sxR:Evidence_param − shift:Evidence_param   -0.009002   -1.58% -0.012973 -0.004540         81
     24          sxM:Evidence_param − allg:Recent   -0.004404   -0.77% -0.011986  0.004491         81
     24          sxM:Evidence_param − allg:Pooled   -0.039501   -6.52% -0.052427 -0.025279         81
     24           sxM:Evidence_param − exM:Recent   -0.002159   -0.38% -0.006369  0.002012         81
     24          sxR:Evidence_param − allg:Recent   -0.010805   -1.89% -0.016977 -0.004771         81
     24           sxR:Evidence_param − exR:Recent   -0.002373   -0.42% -0.006247  0.001512         81
     24                    ty:Pooled − exM:Pooled    0.003945    0.65%  0.001306  0.007236         81
     24                    ty:Recent − exM:Recent    0.007533    1.33%  0.003753  0.012002         81
     24   sty:Evidence_param − sxM:Evidence_param    0.006341    1.12%  0.002505  0.010897         81
     24          sty:Evidence_param − allg:Recent    0.001937    0.34% -0.007718  0.012670         81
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
exB:Evidence_param     0.4270  0.1912  0.1739  0.3340  0.3530
exB:Fixed              0.4260  0.1925  0.1741  0.3314  0.3526
exB:Pooled             0.4258  0.1935  0.1742  0.3307  0.3527
exB:Recent             0.4487  0.1720  0.1708  0.3404  0.3536
exM:Evidence_param     0.4270  0.1912  0.1739  0.3340  0.3530
exM:Fixed              0.4260  0.1925  0.1741  0.3314  0.3526
exM:Pooled             0.4258  0.1935  0.1742  0.3307  0.3527
exM:Recent             0.4487  0.1720  0.1708  0.3404  0.3536
exR:Evidence_param     0.4331  0.1897  0.1677  0.3267  0.3509
exR:Fixed              0.4324  0.1902  0.1670  0.3248  0.3506
exR:Pooled             0.4324  0.1911  0.1669  0.3246  0.3508
exR:Recent             0.4560  0.1744  0.1679  0.3300  0.3523
season:Evidence_param  0.4319  0.1929  0.1758  0.3322  0.3526
season:Fixed           0.4312  0.1943  0.1760  0.3298  0.3523
season:Pooled          0.4309  0.1953  0.1761  0.3292  0.3524
season:Recent          0.4523  0.1740  0.1733  0.3374  0.3524
shift:Evidence_param   0.5140  0.1749  0.1828  0.3315  0.3654
shift:Fixed            0.5094  0.1751  0.1843  0.3308  0.3644
shift:Pooled           0.5088  0.1750  0.1843  0.3306  0.3642
shift:Recent           0.5205  0.1736  0.1807  0.3321  0.3671
sty:Evidence_param     0.4402  0.1745  0.1716  0.3327  0.3536
sty:Fixed              0.4384  0.1745  0.1707  0.3324  0.3531
sty:Pooled             0.4383  0.1742  0.1705  0.3323  0.3529
sty:Recent             0.4442  0.1733  0.1715  0.3329  0.3543
sxM:Evidence_param     0.4433  0.1735  0.1708  0.3391  0.3519
sxM:Fixed              0.4399  0.1742  0.1711  0.3375  0.3510
sxM:Pooled             0.4395  0.1742  0.1711  0.3371  0.3508
sxM:Recent             0.4487  0.1720  0.1708  0.3404  0.3536
sxR:Evidence_param     0.4504  0.1756  0.1675  0.3291  0.3507
sxR:Fixed              0.4471  0.1747  0.1665  0.3277  0.3492
sxR:Pooled             0.4468  0.1744  0.1662  0.3274  0.3489
sxR:Recent             0.4560  0.1744  0.1679  0.3300  0.3523
ty:Evidence_param      0.4264  0.1899  0.1713  0.3295  0.3534
ty:Fixed               0.4254  0.1904  0.1705  0.3274  0.3529
ty:Pooled              0.4255  0.1912  0.1703  0.3272  0.3530
ty:Recent              0.4442  0.1733  0.1715  0.3329  0.3543
```

## 6 个月联合 IBS 相对 B-grid 的变化（负值为改善）

```
phase                     0-3    3-6     6-9   9-12    all
method                                                    
B-native                -4.1%   4.5%    3.6%  -1.1%  -1.5%
V1_Evidence              5.6%  -2.1%   -4.6%   0.6%   1.3%
allg:Evidence_param     -3.5%   4.1%    3.6%  -0.7%  -1.4%
allg:Fixed              -3.8%   4.2%    3.2%  -1.2%  -1.5%
allg:Pooled             -4.0%   4.5%    3.6%  -1.2%  -1.5%
allg:Recent              3.2%   0.5%   -3.2%  -1.1%  -0.8%
exB:Evidence_param     -15.3%  10.6%   -6.9%  -0.6%  -4.6%
exB:Fixed              -15.5%  11.4%   -6.8%  -1.3%  -4.7%
exB:Pooled             -15.6%  12.0%   -6.7%  -1.5%  -4.6%
exB:Recent             -11.0%  -0.5%   -8.6%   1.4%  -4.4%
exM:Evidence_param     -15.3%  10.6%   -6.9%  -0.6%  -4.6%
exM:Fixed              -15.5%  11.4%   -6.8%  -1.3%  -4.7%
exM:Pooled             -15.6%  12.0%   -6.7%  -1.5%  -4.6%
exM:Recent             -11.0%  -0.5%   -8.6%   1.4%  -4.4%
exR:Evidence_param     -14.1%   9.8%  -10.2%  -2.7%  -5.1%
exR:Fixed              -14.2%  10.1%  -10.6%  -3.3%  -5.2%
exR:Pooled             -14.2%  10.6%  -10.7%  -3.4%  -5.2%
exR:Recent              -9.6%   0.9%  -10.1%  -1.7%  -4.8%
season:Evidence_param  -14.4%  11.6%   -5.9%  -1.1%  -4.7%
season:Fixed           -14.5%  12.4%   -5.8%  -1.8%  -4.8%
season:Pooled          -14.6%  13.0%   -5.7%  -2.0%  -4.7%
season:Recent          -10.3%   0.7%   -7.2%   0.4%  -4.7%
shift:Evidence_param     1.9%   1.2%   -2.1%  -1.3%  -1.2%
shift:Fixed              1.0%   1.3%   -1.3%  -1.5%  -1.5%
shift:Pooled             0.9%   1.3%   -1.3%  -1.6%  -1.6%
shift:Recent             3.2%   0.5%   -3.2%  -1.1%  -0.8%
sty:Evidence_param     -12.7%   1.0%   -8.2%  -1.0%  -4.4%
sty:Fixed              -13.1%   1.0%   -8.6%  -1.0%  -4.5%
sty:Pooled             -13.1%   0.8%   -8.7%  -1.1%  -4.6%
sty:Recent             -11.9%   0.3%   -8.2%  -0.9%  -4.2%
sxM:Evidence_param     -12.1%   0.4%   -8.6%   1.0%  -4.9%
sxM:Fixed              -12.8%   0.8%   -8.4%   0.5%  -5.1%
sxM:Pooled             -12.9%   0.8%   -8.4%   0.4%  -5.2%
sxM:Recent             -11.0%  -0.5%   -8.6%   1.4%  -4.4%
sxR:Evidence_param     -10.7%   1.6%  -10.3%  -2.0%  -5.2%
sxR:Fixed              -11.3%   1.1%  -10.9%  -2.4%  -5.6%
sxR:Pooled             -11.4%   0.9%  -11.0%  -2.5%  -5.7%
sxR:Recent              -9.6%   0.9%  -10.1%  -1.7%  -4.8%
ty:Evidence_param      -15.4%   9.9%   -8.3%  -1.9%  -4.5%
ty:Fixed               -15.6%  10.2%   -8.7%  -2.5%  -4.6%
ty:Pooled              -15.6%  10.7%   -8.8%  -2.6%  -4.6%
ty:Recent              -11.9%   0.3%   -8.2%  -0.9%  -4.2%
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
exB:Evidence_param     1.34  1.72  4.04  1.76  2.50
exB:Fixed              1.41  1.76  4.32  1.89  2.63
exB:Pooled             1.46  1.81  4.46  1.95  2.71
exB:Recent             0.95  1.21  3.03  1.35  1.85
exM:Evidence_param     1.34  1.72  4.04  1.76  2.50
exM:Fixed              1.41  1.76  4.32  1.89  2.63
exM:Pooled             1.46  1.81  4.46  1.95  2.71
exM:Recent             0.95  1.21  3.03  1.35  1.85
exR:Evidence_param     2.35  1.52  1.23  1.87  2.43
exR:Fixed              2.59  1.64  1.30  2.02  2.61
exR:Pooled             2.69  1.69  1.34  2.09  2.69
exR:Recent             1.64  1.11  0.93  1.42  1.82
season:Evidence_param  1.33  1.81  4.66  1.75  2.53
season:Fixed           1.40  1.86  4.97  1.88  2.66
season:Pooled          1.45  1.91  5.12  1.94  2.74
season:Recent          0.94  1.27  3.46  1.34  1.86
shift:Evidence_param   1.53  1.10  0.96  1.43  1.81
shift:Fixed            1.59  1.13  0.98  1.47  1.85
shift:Pooled           1.60  1.13  0.98  1.47  1.85
shift:Recent           1.53  1.11  0.97  1.44  1.81
sty:Evidence_param     1.11  0.86  1.40  1.78  1.82
sty:Fixed              1.16  0.86  1.40  1.81  1.85
sty:Pooled             1.16  0.87  1.41  1.82  1.85
sty:Recent             1.10  0.86  1.40  1.78  1.81
sxM:Evidence_param     0.96  1.20  3.03  1.35  1.85
sxM:Fixed              0.98  1.16  3.07  1.40  1.88
sxM:Pooled             0.99  1.15  3.07  1.40  1.88
sxM:Recent             0.95  1.21  3.03  1.35  1.85
sxR:Evidence_param     1.65  1.10  0.92  1.41  1.81
sxR:Fixed              1.74  1.13  0.93  1.44  1.85
sxR:Pooled             1.74  1.13  0.93  1.45  1.85
sxR:Recent             1.64  1.11  0.93  1.42  1.82
ty:Evidence_param      1.55  1.19  1.83  2.28  2.42
ty:Fixed               1.67  1.26  2.04  2.55  2.62
ty:Pooled              1.73  1.30  2.12  2.63  2.70
ty:Recent              1.10  0.86  1.40  1.78  1.81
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
exB:Evidence_param     1.10  0.62  0.10  0.71  0.75
exB:Fixed              1.08  0.62  0.10  0.70  0.74
exB:Pooled             1.07  0.61  0.10  0.69  0.73
exB:Recent             1.45  0.80  0.14  1.00  0.99
exM:Evidence_param     1.10  0.62  0.10  0.71  0.75
exM:Fixed              1.08  0.62  0.10  0.70  0.74
exM:Pooled             1.07  0.61  0.10  0.69  0.73
exM:Recent             1.45  0.80  0.14  1.00  0.99
exR:Evidence_param     1.08  0.64  0.10  0.70  0.76
exR:Fixed              1.06  0.63  0.10  0.69  0.74
exR:Pooled             1.05  0.62  0.10  0.68  0.73
exR:Recent             1.42  0.82  0.14  0.98  1.00
season:Evidence_param  1.09  0.62  0.11  0.69  0.75
season:Fixed           1.07  0.61  0.11  0.69  0.74
season:Pooled          1.06  0.61  0.11  0.68  0.73
season:Recent          1.43  0.78  0.15  0.97  0.98
shift:Evidence_param   1.97  1.29  0.07  0.51  0.97
shift:Fixed            1.89  1.22  0.07  0.48  0.92
shift:Pooled           1.88  1.22  0.07  0.48  0.92
shift:Recent           2.06  1.36  0.07  0.54  1.03
sty:Evidence_param     1.40  0.80  0.14  0.95  0.98
sty:Fixed              1.36  0.79  0.13  0.92  0.95
sty:Pooled             1.36  0.79  0.13  0.92  0.95
sty:Recent             1.45  0.82  0.14  0.99  1.00
sxM:Evidence_param     1.40  0.78  0.13  0.96  0.96
sxM:Fixed              1.36  0.77  0.13  0.94  0.94
sxM:Pooled             1.36  0.77  0.13  0.94  0.94
sxM:Recent             1.45  0.80  0.14  1.00  0.99
sxR:Evidence_param     1.37  0.80  0.14  0.94  0.97
sxR:Fixed              1.33  0.79  0.14  0.91  0.94
sxR:Pooled             1.32  0.79  0.14  0.91  0.94
sxR:Recent             1.42  0.82  0.14  0.98  1.00
ty:Evidence_param      1.10  0.64  0.10  0.71  0.76
ty:Fixed               1.08  0.63  0.10  0.69  0.75
ty:Pooled              1.07  0.62  0.10  0.68  0.74
ty:Recent              1.45  0.82  0.14  0.99  1.00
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
exB:Evidence_param     0.4680  0.3644  0.3524  0.3966  0.4437
exB:Fixed              0.4636  0.3661  0.3546  0.3951  0.4443
exB:Pooled             0.4638  0.3671  0.3555  0.3953  0.4450
exB:Recent             0.4551  0.3566  0.3389  0.3834  0.4317
exM:Evidence_param     0.4680  0.3644  0.3524  0.3966  0.4437
exM:Fixed              0.4636  0.3661  0.3546  0.3951  0.4443
exM:Pooled             0.4638  0.3671  0.3555  0.3953  0.4450
exM:Recent             0.4551  0.3566  0.3389  0.3834  0.4317
exR:Evidence_param     0.4631  0.3665  0.3455  0.3866  0.4389
exR:Fixed              0.4612  0.3672  0.3465  0.3858  0.4392
exR:Pooled             0.4626  0.3678  0.3470  0.3864  0.4399
exR:Recent             0.4426  0.3669  0.3382  0.3713  0.4291
season:Evidence_param  0.4778  0.3641  0.3521  0.3944  0.4423
season:Fixed           0.4735  0.3659  0.3542  0.3930  0.4429
season:Pooled          0.4740  0.3668  0.3551  0.3932  0.4437
season:Recent          0.4597  0.3564  0.3395  0.3805  0.4296
shift:Evidence_param   0.4692  0.3757  0.3502  0.3934  0.4424
shift:Fixed            0.4708  0.3754  0.3526  0.3964  0.4440
shift:Pooled           0.4708  0.3752  0.3527  0.3964  0.4440
shift:Recent           0.4693  0.3760  0.3475  0.3913  0.4416
sty:Evidence_param     0.4349  0.3624  0.3423  0.3765  0.4353
sty:Fixed              0.4400  0.3622  0.3420  0.3776  0.4357
sty:Pooled             0.4403  0.3620  0.3417  0.3775  0.4356
sty:Recent             0.4304  0.3638  0.3424  0.3755  0.4353
sxM:Evidence_param     0.4577  0.3562  0.3395  0.3838  0.4316
sxM:Fixed              0.4568  0.3568  0.3403  0.3830  0.4316
sxM:Pooled             0.4561  0.3570  0.3403  0.3825  0.4314
sxM:Recent             0.4551  0.3566  0.3389  0.3834  0.4317
sxR:Evidence_param     0.4470  0.3654  0.3380  0.3726  0.4294
sxR:Fixed              0.4497  0.3639  0.3375  0.3731  0.4290
sxR:Pooled             0.4498  0.3637  0.3373  0.3730  0.4288
sxR:Recent             0.4426  0.3669  0.3382  0.3713  0.4291
ty:Evidence_param      0.4557  0.3653  0.3502  0.3916  0.4446
ty:Fixed               0.4536  0.3658  0.3511  0.3908  0.4449
ty:Pooled              0.4551  0.3663  0.3516  0.3915  0.4456
ty:Recent              0.4304  0.3638  0.3424  0.3755  0.4353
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
exB:Evidence_param      -2.3%  -0.2%  -0.9%  -3.7%  -2.4%
exB:Fixed               -3.2%   0.3%  -0.3%  -4.0%  -2.3%
exB:Pooled              -3.2%   0.6%  -0.0%  -4.0%  -2.1%
exB:Recent              -5.0%  -2.3%  -4.7%  -6.9%  -5.1%
exM:Evidence_param      -2.3%  -0.2%  -0.9%  -3.7%  -2.4%
exM:Fixed               -3.2%   0.3%  -0.3%  -4.0%  -2.3%
exM:Pooled              -3.2%   0.6%  -0.0%  -4.0%  -2.1%
exM:Recent              -5.0%  -2.3%  -4.7%  -6.9%  -5.1%
exR:Evidence_param      -3.3%   0.4%  -2.9%  -6.1%  -3.5%
exR:Fixed               -3.7%   0.6%  -2.6%  -6.3%  -3.4%
exR:Pooled              -3.4%   0.8%  -2.4%  -6.1%  -3.3%
exR:Recent              -7.6%   0.5%  -4.9%  -9.8%  -5.6%
season:Evidence_param   -0.3%  -0.2%  -1.0%  -4.2%  -2.7%
season:Fixed            -1.1%   0.2%  -0.4%  -4.5%  -2.6%
season:Pooled           -1.0%   0.5%  -0.2%  -4.5%  -2.4%
season:Recent           -4.0%  -2.4%  -4.5%  -7.6%  -5.5%
shift:Evidence_param    -2.0%   2.9%  -1.5%  -4.4%  -2.7%
shift:Fixed             -1.7%   2.8%  -0.8%  -3.7%  -2.4%
shift:Pooled            -1.7%   2.8%  -0.8%  -3.7%  -2.4%
shift:Recent            -2.0%   3.0%  -2.3%  -5.0%  -2.9%
sty:Evidence_param      -9.2%  -0.7%  -3.8%  -8.6%  -4.3%
sty:Fixed               -8.1%  -0.8%  -3.8%  -8.3%  -4.2%
sty:Pooled              -8.1%  -0.8%  -3.9%  -8.3%  -4.2%
sty:Recent             -10.1%  -0.3%  -3.7%  -8.8%  -4.3%
sxM:Evidence_param      -4.4%  -2.4%  -4.5%  -6.8%  -5.1%
sxM:Fixed               -4.6%  -2.2%  -4.3%  -7.0%  -5.1%
sxM:Pooled              -4.8%  -2.2%  -4.3%  -7.1%  -5.1%
sxM:Recent              -5.0%  -2.3%  -4.7%  -6.9%  -5.1%
sxR:Evidence_param      -6.7%   0.1%  -5.0%  -9.5%  -5.6%
sxR:Fixed               -6.1%  -0.3%  -5.1%  -9.4%  -5.7%
sxR:Pooled              -6.1%  -0.4%  -5.2%  -9.4%  -5.7%
sxR:Recent              -7.6%   0.5%  -4.9%  -9.8%  -5.6%
ty:Evidence_param       -4.9%   0.1%  -1.5%  -4.9%  -2.2%
ty:Fixed                -5.3%   0.2%  -1.3%  -5.1%  -2.2%
ty:Pooled               -5.0%   0.4%  -1.1%  -4.9%  -2.0%
ty:Recent              -10.1%  -0.3%  -3.7%  -8.8%  -4.3%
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
exB:Evidence_param     1.31  1.49  1.76  1.58  1.88
exB:Fixed              1.40  1.52  1.81  1.66  1.95
exB:Pooled             1.44  1.56  1.85  1.70  2.00
exB:Recent             0.96  1.07  1.29  1.19  1.40
exM:Evidence_param     1.31  1.49  1.76  1.58  1.88
exM:Fixed              1.40  1.52  1.81  1.66  1.95
exM:Pooled             1.44  1.56  1.85  1.70  2.00
exM:Recent             0.96  1.07  1.29  1.19  1.40
exR:Evidence_param     1.49  1.33  1.55  1.56  1.79
exR:Fixed              1.59  1.40  1.63  1.64  1.88
exR:Pooled             1.64  1.45  1.68  1.68  1.93
exR:Recent             1.02  0.92  1.12  1.14  1.29
season:Evidence_param  1.34  1.50  1.79  1.59  1.90
season:Fixed           1.43  1.54  1.85  1.67  1.97
season:Pooled          1.48  1.57  1.89  1.71  2.02
season:Recent          0.96  1.07  1.30  1.20  1.41
shift:Evidence_param   1.03  0.90  1.15  1.23  1.34
shift:Fixed            1.04  0.90  1.15  1.23  1.34
shift:Pooled           1.05  0.90  1.15  1.23  1.34
shift:Recent           1.01  0.89  1.14  1.21  1.32
sty:Evidence_param     1.15  0.91  1.15  1.28  1.37
sty:Fixed              1.17  0.90  1.13  1.26  1.36
sty:Pooled             1.17  0.90  1.13  1.26  1.35
sty:Recent             1.15  0.92  1.16  1.29  1.38
sxM:Evidence_param     0.97  1.04  1.27  1.19  1.39
sxM:Fixed              1.00  0.98  1.21  1.19  1.36
sxM:Pooled             1.00  0.97  1.20  1.19  1.35
sxM:Recent             0.96  1.07  1.29  1.19  1.40
sxR:Evidence_param     1.05  0.93  1.13  1.16  1.31
sxR:Fixed              1.07  0.93  1.12  1.15  1.30
sxR:Pooled             1.07  0.92  1.11  1.15  1.30
sxR:Recent             1.02  0.92  1.12  1.14  1.29
ty:Evidence_param      1.56  1.26  1.54  1.68  1.83
ty:Fixed               1.68  1.32  1.62  1.78  1.93
ty:Pooled              1.73  1.36  1.66  1.83  1.98
ty:Recent              1.15  0.92  1.16  1.29  1.38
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
exB:Evidence_param     0.59  0.92  0.86  0.60  0.73
exB:Fixed              0.58  0.91  0.84  0.59  0.71
exB:Pooled             0.57  0.91  0.84  0.58  0.71
exB:Recent             0.72  1.10  1.01  0.71  0.86
exM:Evidence_param     0.59  0.92  0.86  0.60  0.73
exM:Fixed              0.58  0.91  0.84  0.59  0.71
exM:Pooled             0.57  0.91  0.84  0.58  0.71
exM:Recent             0.72  1.10  1.01  0.71  0.86
exR:Evidence_param     0.58  0.95  0.89  0.61  0.74
exR:Fixed              0.56  0.93  0.87  0.60  0.73
exR:Pooled             0.56  0.92  0.87  0.59  0.72
exR:Recent             0.70  1.14  1.06  0.73  0.88
season:Evidence_param  0.59  0.91  0.86  0.60  0.72
season:Fixed           0.58  0.90  0.85  0.59  0.71
season:Pooled          0.58  0.89  0.84  0.58  0.71
season:Recent          0.73  1.08  1.01  0.71  0.85
shift:Evidence_param   0.64  1.09  1.03  0.71  0.85
shift:Fixed            0.64  1.10  1.03  0.70  0.85
shift:Pooled           0.64  1.11  1.03  0.70  0.85
shift:Recent           0.63  1.07  1.01  0.70  0.84
sty:Evidence_param     0.71  1.14  1.04  0.71  0.87
sty:Fixed              0.70  1.15  1.06  0.71  0.88
sty:Pooled             0.70  1.15  1.06  0.72  0.88
sty:Recent             0.71  1.15  1.04  0.70  0.87
sxM:Evidence_param     0.72  1.10  1.01  0.72  0.87
sxM:Fixed              0.71  1.11  1.03  0.72  0.87
sxM:Pooled             0.71  1.11  1.03  0.73  0.87
sxM:Recent             0.72  1.10  1.01  0.71  0.86
sxR:Evidence_param     0.70  1.13  1.06  0.74  0.89
sxR:Fixed              0.69  1.14  1.07  0.74  0.90
sxR:Pooled             0.69  1.14  1.07  0.74  0.90
sxR:Recent             0.70  1.14  1.06  0.73  0.88
ty:Evidence_param      0.58  0.95  0.88  0.59  0.73
ty:Fixed               0.57  0.94  0.86  0.58  0.72
ty:Pooled              0.56  0.93  0.86  0.58  0.71
ty:Recent              0.71  1.15  1.04  0.70  0.87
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
exB:Evidence_param     0.5182  0.4750  0.5078  0.4928  0.5228
exB:Fixed              0.5157  0.4756  0.5095  0.4910  0.5209
exB:Pooled             0.5160  0.4765  0.5106  0.4911  0.5212
exB:Recent             0.5078  0.4584  0.4859  0.4783  0.5064
exM:Evidence_param     0.5182  0.4750  0.5078  0.4928  0.5228
exM:Fixed              0.5157  0.4756  0.5095  0.4910  0.5209
exM:Pooled             0.5160  0.4765  0.5106  0.4911  0.5212
exM:Recent             0.5078  0.4584  0.4859  0.4783  0.5064
exR:Evidence_param     0.5157  0.4775  0.4921  0.4734  0.5046
exR:Fixed              0.5153  0.4781  0.4940  0.4737  0.5049
exR:Pooled             0.5165  0.4789  0.4951  0.4749  0.5064
exR:Recent             0.4971  0.4628  0.4711  0.4505  0.4795
season:Evidence_param  0.5248  0.4792  0.5096  0.4888  0.5214
season:Fixed           0.5223  0.4799  0.5111  0.4871  0.5196
season:Pooled          0.5227  0.4809  0.5121  0.4872  0.5200
season:Recent          0.5110  0.4607  0.4884  0.4743  0.5041
shift:Evidence_param   0.5117  0.4658  0.4802  0.4646  0.4891
shift:Fixed            0.5145  0.4673  0.4824  0.4679  0.4920
shift:Pooled           0.5145  0.4674  0.4825  0.4680  0.4921
shift:Recent           0.5115  0.4655  0.4787  0.4635  0.4882
sty:Evidence_param     0.4885  0.4594  0.4819  0.4554  0.4855
sty:Fixed              0.4920  0.4614  0.4833  0.4570  0.4870
sty:Pooled             0.4922  0.4615  0.4833  0.4570  0.4871
sty:Recent             0.4868  0.4597  0.4822  0.4552  0.4846
sxM:Evidence_param     0.5081  0.4595  0.4872  0.4781  0.5069
sxM:Fixed              0.5069  0.4604  0.4886  0.4770  0.5055
sxM:Pooled             0.5062  0.4605  0.4887  0.4763  0.5049
sxM:Recent             0.5078  0.4584  0.4859  0.4783  0.5064
sxR:Evidence_param     0.4993  0.4637  0.4715  0.4513  0.4811
sxR:Fixed              0.5010  0.4647  0.4728  0.4522  0.4819
sxR:Pooled             0.5010  0.4648  0.4728  0.4522  0.4819
sxR:Recent             0.4971  0.4628  0.4711  0.4505  0.4795
ty:Evidence_param      0.5093  0.4749  0.5011  0.4796  0.5103
ty:Fixed               0.5086  0.4755  0.5029  0.4798  0.5105
ty:Pooled              0.5100  0.4763  0.5038  0.4811  0.5119
ty:Recent              0.4868  0.4597  0.4822  0.4552  0.4846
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
exB:Evidence_param     -0.7%   0.9%   1.4%   1.6%   2.6%
exB:Fixed              -1.2%   1.0%   1.7%   1.2%   2.2%
exB:Pooled             -1.2%   1.2%   2.0%   1.2%   2.3%
exB:Recent             -2.7%  -2.6%  -3.0%  -1.4%  -0.6%
exM:Evidence_param     -0.7%   0.9%   1.4%   1.6%   2.6%
exM:Fixed              -1.2%   1.0%   1.7%   1.2%   2.2%
exM:Pooled             -1.2%   1.2%   2.0%   1.2%   2.3%
exM:Recent             -2.7%  -2.6%  -3.0%  -1.4%  -0.6%
exR:Evidence_param     -1.2%   1.4%  -1.7%  -2.4%  -1.0%
exR:Fixed              -1.3%   1.6%  -1.3%  -2.4%  -0.9%
exR:Pooled             -1.1%   1.7%  -1.1%  -2.1%  -0.6%
exR:Recent             -4.8%  -1.7%  -5.9%  -7.2%  -5.9%
season:Evidence_param   0.5%   1.8%   1.8%   0.7%   2.3%
season:Fixed            0.0%   2.0%   2.1%   0.4%   2.0%
season:Pooled           0.1%   2.2%   2.3%   0.4%   2.1%
season:Recent          -2.1%  -2.1%  -2.5%  -2.2%  -1.1%
shift:Evidence_param   -2.0%  -1.1%  -4.1%  -4.2%  -4.0%
shift:Fixed            -1.5%  -0.7%  -3.7%  -3.6%  -3.4%
shift:Pooled           -1.5%  -0.7%  -3.6%  -3.5%  -3.4%
shift:Recent           -2.0%  -1.1%  -4.4%  -4.5%  -4.2%
sty:Evidence_param     -6.4%  -2.4%  -3.8%  -6.1%  -4.7%
sty:Fixed              -5.8%  -2.0%  -3.5%  -5.8%  -4.4%
sty:Pooled             -5.7%  -2.0%  -3.5%  -5.8%  -4.4%
sty:Recent             -6.7%  -2.3%  -3.7%  -6.2%  -4.9%
sxM:Evidence_param     -2.7%  -2.4%  -2.7%  -1.5%  -0.5%
sxM:Fixed              -2.9%  -2.2%  -2.4%  -1.7%  -0.8%
sxM:Pooled             -3.0%  -2.2%  -2.4%  -1.8%  -0.9%
sxM:Recent             -2.7%  -2.6%  -3.0%  -1.4%  -0.6%
sxR:Evidence_param     -4.4%  -1.5%  -5.8%  -7.0%  -5.6%
sxR:Fixed              -4.0%  -1.3%  -5.6%  -6.8%  -5.4%
sxR:Pooled             -4.0%  -1.3%  -5.6%  -6.8%  -5.4%
sxR:Recent             -4.8%  -1.7%  -5.9%  -7.2%  -5.9%
ty:Evidence_param      -2.4%   0.9%   0.1%  -1.2%   0.2%
ty:Fixed               -2.6%   1.0%   0.4%  -1.1%   0.2%
ty:Pooled              -2.3%   1.2%   0.6%  -0.8%   0.5%
ty:Recent              -6.7%  -2.3%  -3.7%  -6.2%  -4.9%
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
exB:Evidence_param     1.18  1.72  2.42  1.40  1.45
exB:Fixed              1.24  1.74  2.45  1.46  1.52
exB:Pooled             1.27  1.76  2.49  1.50  1.56
exB:Recent             0.90  1.36  1.81  1.08  1.11
exM:Evidence_param     1.18  1.72  2.42  1.40  1.45
exM:Fixed              1.24  1.74  2.45  1.46  1.52
exM:Pooled             1.27  1.76  2.49  1.50  1.56
exM:Recent             0.90  1.36  1.81  1.08  1.11
exR:Evidence_param     1.45  1.78  1.97  1.49  1.58
exR:Fixed              1.53  1.80  2.00  1.57  1.66
exR:Pooled             1.58  1.82  2.02  1.61  1.70
exR:Recent             1.03  1.33  1.55  1.13  1.18
season:Evidence_param  1.20  1.75  2.49  1.41  1.47
season:Fixed           1.26  1.77  2.52  1.48  1.54
season:Pooled          1.29  1.79  2.56  1.51  1.58
season:Recent          0.91  1.38  1.86  1.08  1.12
shift:Evidence_param   1.00  1.28  1.58  1.16  1.18
shift:Fixed            0.98  1.27  1.57  1.13  1.15
shift:Pooled           0.98  1.27  1.57  1.12  1.15
shift:Recent           1.02  1.31  1.62  1.18  1.21
sty:Evidence_param     0.94  1.21  1.77  1.21  1.21
sty:Fixed              0.92  1.15  1.75  1.17  1.17
sty:Pooled             0.92  1.15  1.75  1.17  1.17
sty:Recent             0.99  1.31  1.79  1.23  1.25
sxM:Evidence_param     0.86  1.25  1.83  1.06  1.08
sxM:Fixed              0.85  1.22  1.81  1.04  1.06
sxM:Pooled             0.84  1.21  1.81  1.04  1.06
sxM:Recent             0.90  1.36  1.81  1.08  1.11
sxR:Evidence_param     1.02  1.31  1.52  1.11  1.16
sxR:Fixed              1.00  1.29  1.49  1.07  1.12
sxR:Pooled             1.00  1.29  1.49  1.07  1.12
sxR:Recent             1.03  1.33  1.55  1.13  1.18
ty:Evidence_param      1.30  1.63  2.29  1.58  1.61
ty:Fixed               1.38  1.64  2.32  1.67  1.69
ty:Pooled              1.41  1.66  2.35  1.71  1.73
ty:Recent              0.99  1.31  1.79  1.23  1.25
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
exB:Evidence_param     0.87  0.81  0.75  0.77  0.77
exB:Fixed              0.86  0.81  0.74  0.76  0.76
exB:Pooled             0.86  0.81  0.74  0.76  0.76
exB:Recent             0.95  0.86  0.80  0.85  0.85
exM:Evidence_param     0.87  0.81  0.75  0.77  0.77
exM:Fixed              0.86  0.81  0.74  0.76  0.76
exM:Pooled             0.86  0.81  0.74  0.76  0.76
exM:Recent             0.95  0.86  0.80  0.85  0.85
exR:Evidence_param     0.85  0.82  0.76  0.77  0.77
exR:Fixed              0.84  0.81  0.76  0.76  0.75
exR:Pooled             0.84  0.81  0.76  0.75  0.75
exR:Recent             0.93  0.87  0.82  0.85  0.84
season:Evidence_param  0.86  0.80  0.75  0.77  0.77
season:Fixed           0.85  0.80  0.74  0.76  0.76
season:Pooled          0.85  0.80  0.74  0.75  0.75
season:Recent          0.93  0.85  0.79  0.84  0.84
shift:Evidence_param   1.01  0.93  0.77  0.84  0.86
shift:Fixed            1.03  0.95  0.78  0.86  0.88
shift:Pooled           1.04  0.95  0.78  0.86  0.88
shift:Recent           0.99  0.91  0.75  0.82  0.84
sty:Evidence_param     0.96  0.89  0.83  0.85  0.85
sty:Fixed              1.01  0.93  0.86  0.89  0.90
sty:Pooled             1.01  0.93  0.86  0.90  0.90
sty:Recent             0.92  0.87  0.80  0.82  0.82
sxM:Evidence_param     0.99  0.90  0.83  0.88  0.88
sxM:Fixed              1.03  0.92  0.85  0.92  0.92
sxM:Pooled             1.03  0.92  0.85  0.92  0.92
sxM:Recent             0.95  0.86  0.80  0.85  0.85
sxR:Evidence_param     0.97  0.90  0.85  0.88  0.87
sxR:Fixed              1.00  0.92  0.87  0.92  0.91
sxR:Pooled             1.00  0.93  0.87  0.92  0.91
sxR:Recent             0.93  0.87  0.82  0.85  0.84
ty:Evidence_param      0.86  0.82  0.75  0.76  0.76
ty:Fixed               0.85  0.82  0.75  0.74  0.75
ty:Pooled              0.84  0.82  0.75  0.74  0.74
ty:Recent              0.92  0.87  0.80  0.82  0.82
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
exB:Evidence_param     0.5804  0.4885  0.5409  0.5826  0.5989
exB:Fixed              0.5823  0.4893  0.5426  0.5849  0.6012
exB:Pooled             0.5834  0.4901  0.5438  0.5863  0.6027
exB:Recent             0.5564  0.4705  0.5165  0.5544  0.5685
exM:Evidence_param     0.5804  0.4885  0.5409  0.5826  0.5989
exM:Fixed              0.5823  0.4893  0.5426  0.5849  0.6012
exM:Pooled             0.5834  0.4901  0.5438  0.5863  0.6027
exM:Recent             0.5564  0.4705  0.5165  0.5544  0.5685
exR:Evidence_param     0.5942  0.4906  0.5248  0.5735  0.5921
exR:Fixed              0.5964  0.4913  0.5268  0.5763  0.5948
exR:Pooled             0.5975  0.4920  0.5279  0.5777  0.5963
exR:Recent             0.5674  0.4747  0.5027  0.5457  0.5623
season:Evidence_param  0.5861  0.4924  0.5430  0.5810  0.5987
season:Fixed           0.5879  0.4932  0.5445  0.5832  0.6008
season:Pooled          0.5889  0.4941  0.5456  0.5846  0.6023
season:Recent          0.5626  0.4738  0.5194  0.5531  0.5684
shift:Evidence_param   0.5622  0.4728  0.5106  0.5605  0.5689
shift:Fixed            0.5624  0.4742  0.5121  0.5611  0.5695
shift:Pooled           0.5624  0.4743  0.5121  0.5611  0.5696
shift:Recent           0.5653  0.4723  0.5110  0.5626  0.5708
sty:Evidence_param     0.5540  0.4718  0.5121  0.5556  0.5727
sty:Fixed              0.5533  0.4732  0.5130  0.5559  0.5729
sty:Pooled             0.5531  0.4732  0.5130  0.5558  0.5729
sty:Recent             0.5602  0.4720  0.5137  0.5602  0.5760
sxM:Evidence_param     0.5505  0.4718  0.5167  0.5509  0.5663
sxM:Fixed              0.5492  0.4719  0.5176  0.5513  0.5665
sxM:Pooled             0.5490  0.4719  0.5177  0.5512  0.5664
sxM:Recent             0.5564  0.4705  0.5165  0.5544  0.5685
sxR:Evidence_param     0.5619  0.4756  0.5014  0.5421  0.5599
sxR:Fixed              0.5615  0.4761  0.5024  0.5422  0.5599
sxR:Pooled             0.5614  0.4761  0.5024  0.5421  0.5598
sxR:Recent             0.5674  0.4747  0.5027  0.5457  0.5623
ty:Evidence_param      0.5865  0.4884  0.5345  0.5856  0.6028
ty:Fixed               0.5883  0.4891  0.5363  0.5882  0.6053
ty:Pooled              0.5894  0.4898  0.5373  0.5895  0.6067
ty:Recent              0.5602  0.4720  0.5137  0.5602  0.5760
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
exB:Evidence_param     -1.3%   1.8%   1.1%  -2.4%  -1.0%
exB:Fixed              -1.0%   2.0%   1.4%  -2.0%  -0.6%
exB:Pooled             -0.8%   2.2%   1.7%  -1.8%  -0.4%
exB:Recent             -5.4%  -1.9%  -3.4%  -7.1%  -6.0%
exM:Evidence_param     -1.3%   1.8%   1.1%  -2.4%  -1.0%
exM:Fixed              -1.0%   2.0%   1.4%  -2.0%  -0.6%
exM:Pooled             -0.8%   2.2%   1.7%  -1.8%  -0.4%
exM:Recent             -5.4%  -1.9%  -3.4%  -7.1%  -6.0%
exR:Evidence_param      1.0%   2.3%  -1.9%  -3.9%  -2.1%
exR:Fixed               1.4%   2.4%  -1.5%  -3.4%  -1.7%
exR:Pooled              1.6%   2.6%  -1.3%  -3.2%  -1.4%
exR:Recent             -3.5%  -1.0%  -6.0%  -8.6%  -7.0%
season:Evidence_param  -0.3%   2.7%   1.5%  -2.6%  -1.0%
season:Fixed           -0.0%   2.8%   1.8%  -2.3%  -0.7%
season:Pooled           0.1%   3.0%   2.0%  -2.1%  -0.4%
season:Recent          -4.3%  -1.2%  -2.9%  -7.3%  -6.0%
shift:Evidence_param   -4.4%  -1.4%  -4.5%  -6.1%  -5.9%
shift:Fixed            -4.4%  -1.1%  -4.3%  -6.0%  -5.8%
shift:Pooled           -4.4%  -1.1%  -4.2%  -6.0%  -5.8%
shift:Recent           -3.9%  -1.5%  -4.5%  -5.7%  -5.6%
sty:Evidence_param     -5.8%  -1.7%  -4.2%  -6.9%  -5.3%
sty:Fixed              -5.9%  -1.4%  -4.1%  -6.9%  -5.3%
sty:Pooled             -5.9%  -1.4%  -4.1%  -6.9%  -5.3%
sty:Recent             -4.7%  -1.6%  -4.0%  -6.1%  -4.8%
sxM:Evidence_param     -6.4%  -1.6%  -3.4%  -7.7%  -6.4%
sxM:Fixed              -6.6%  -1.6%  -3.2%  -7.6%  -6.4%
sxM:Pooled             -6.6%  -1.6%  -3.2%  -7.6%  -6.4%
sxM:Recent             -5.4%  -1.9%  -3.4%  -7.1%  -6.0%
sxR:Evidence_param     -4.5%  -0.8%  -6.2%  -9.2%  -7.4%
sxR:Fixed              -4.5%  -0.7%  -6.1%  -9.2%  -7.4%
sxR:Pooled             -4.5%  -0.7%  -6.1%  -9.2%  -7.4%
sxR:Recent             -3.5%  -1.0%  -6.0%  -8.6%  -7.0%
ty:Evidence_param      -0.3%   1.8%  -0.1%  -1.9%  -0.3%
ty:Fixed                0.0%   2.0%   0.3%  -1.4%   0.1%
ty:Pooled               0.2%   2.1%   0.5%  -1.2%   0.3%
ty:Recent              -4.7%  -1.6%  -4.0%  -6.1%  -4.8%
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
exB:Evidence_param     2.03  1.56  2.00  2.11  2.20
exB:Fixed              2.06  1.57  2.03  2.14  2.23
exB:Pooled             2.09  1.59  2.05  2.16  2.25
exB:Recent             1.67  1.29  1.63  1.75  1.82
exM:Evidence_param     2.03  1.56  2.00  2.11  2.20
exM:Fixed              2.06  1.57  2.03  2.14  2.23
exM:Pooled             2.09  1.59  2.05  2.16  2.25
exM:Recent             1.67  1.29  1.63  1.75  1.82
exR:Evidence_param     2.32  1.54  1.83  1.99  2.10
exR:Fixed              2.36  1.56  1.85  2.02  2.13
exR:Pooled             2.38  1.58  1.87  2.04  2.15
exR:Recent             1.81  1.21  1.48  1.64  1.71
season:Evidence_param  2.08  1.59  2.04  2.11  2.21
season:Fixed           2.11  1.60  2.07  2.14  2.24
season:Pooled          2.14  1.62  2.09  2.16  2.27
season:Recent          1.71  1.30  1.67  1.75  1.83
shift:Evidence_param   1.70  1.14  1.47  1.67  1.70
shift:Fixed            1.65  1.11  1.44  1.64  1.66
shift:Pooled           1.65  1.11  1.44  1.63  1.66
shift:Recent           1.78  1.20  1.56  1.77  1.79
sty:Evidence_param     1.63  1.13  1.49  1.71  1.72
sty:Fixed              1.56  1.05  1.40  1.63  1.64
sty:Pooled             1.56  1.05  1.40  1.63  1.63
sty:Recent             1.71  1.24  1.62  1.83  1.85
sxM:Evidence_param     1.54  1.15  1.50  1.63  1.68
sxM:Fixed              1.50  1.10  1.44  1.58  1.63
sxM:Pooled             1.49  1.09  1.44  1.58  1.62
sxM:Recent             1.67  1.29  1.63  1.75  1.82
sxR:Evidence_param     1.72  1.15  1.40  1.55  1.61
sxR:Fixed              1.65  1.11  1.35  1.50  1.57
sxR:Pooled             1.65  1.11  1.35  1.50  1.56
sxR:Recent             1.81  1.21  1.48  1.64  1.71
ty:Evidence_param      2.18  1.49  1.92  2.18  2.21
ty:Fixed               2.21  1.50  1.95  2.21  2.24
ty:Pooled              2.23  1.52  1.97  2.23  2.26
ty:Recent              1.71  1.24  1.62  1.83  1.85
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
exB:Evidence_param     0.67  0.84  0.78  0.67  0.68
exB:Fixed              0.67  0.84  0.78  0.67  0.68
exB:Pooled             0.67  0.84  0.78  0.66  0.68
exB:Recent             0.70  0.90  0.85  0.72  0.73
exM:Evidence_param     0.67  0.84  0.78  0.67  0.68
exM:Fixed              0.67  0.84  0.78  0.67  0.68
exM:Pooled             0.67  0.84  0.78  0.66  0.68
exM:Recent             0.70  0.90  0.85  0.72  0.73
exR:Evidence_param     0.66  0.85  0.80  0.68  0.69
exR:Fixed              0.65  0.85  0.80  0.68  0.69
exR:Pooled             0.65  0.84  0.80  0.68  0.69
exR:Recent             0.69  0.91  0.87  0.74  0.75
season:Evidence_param  0.67  0.84  0.78  0.67  0.68
season:Fixed           0.66  0.83  0.78  0.67  0.68
season:Pooled          0.66  0.83  0.78  0.66  0.68
season:Recent          0.69  0.89  0.84  0.71  0.73
shift:Evidence_param   0.72  0.92  0.85  0.72  0.74
shift:Fixed            0.72  0.93  0.86  0.73  0.75
shift:Pooled           0.73  0.94  0.86  0.73  0.75
shift:Recent           0.70  0.90  0.83  0.70  0.72
sty:Evidence_param     0.72  0.93  0.87  0.73  0.75
sty:Fixed              0.74  0.96  0.90  0.75  0.78
sty:Pooled             0.74  0.96  0.90  0.76  0.78
sty:Recent             0.69  0.90  0.85  0.71  0.73
sxM:Evidence_param     0.74  0.93  0.87  0.74  0.76
sxM:Fixed              0.75  0.95  0.89  0.76  0.78
sxM:Pooled             0.76  0.95  0.89  0.76  0.78
sxM:Recent             0.70  0.90  0.85  0.72  0.73
sxR:Evidence_param     0.72  0.93  0.89  0.76  0.77
sxR:Fixed              0.73  0.95  0.91  0.78  0.79
sxR:Pooled             0.73  0.96  0.91  0.78  0.79
sxR:Recent             0.69  0.91  0.87  0.74  0.75
ty:Evidence_param      0.66  0.85  0.79  0.67  0.68
ty:Fixed               0.66  0.85  0.79  0.66  0.68
ty:Pooled              0.66  0.85  0.79  0.66  0.68
ty:Recent              0.69  0.90  0.85  0.71  0.73
```

