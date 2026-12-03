# FD-RSF 第 3 步执行报告

本报告描述固定方案的观测结果，不作通过／不通过或方法选择判定。差 = 前者 − 后者，负值表示联合 IBS 较低；相对差 = 差／参照 IBS。95% 区间按公司配对重采样 1,000 次，模型固定；公司内先平均成熟周，再对公司等权。

基线：`984cf7b85f93c37dd4c0eb2de49a76f89aaa8f0b`；补丁 SHA-256：`1f0ad1f89e7d721050a22c6fd7309b867c47a3f4d923ee91889c45dd476ffcc6`。哈希、git apply --check 和静态语法检查均通过；给定实验代码与阈值未修改。

标签：allg=第 1 步；shift、season=第 2 步；exB=精确季节两原因，exR=仅恢复季节，exM=退市混合季节；sxM/sxR=对应季节方案加 shift_leaf；ty/sty=分类型及其 shift_leaf 组合。

## 2023–2025 年合并

### 1. 日历季节对比

| months | pair | difference | relative_pct | CI_low | CI_high | companies |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | exB:Pooled − season:Pooled | 0.000286 | 0.081099 | -0.000804 | 0.001380 | 134 |
| 6 | exR:Pooled − allg:Pooled | -0.013622 | -3.738352 | -0.023720 | -0.002806 | 134 |
| 6 | exM:Pooled − allg:Pooled | -0.011651 | -3.197459 | -0.023634 | 0.001793 | 134 |
| 6 | exM:Pooled − exB:Pooled | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 134 |
| 6 | exR:Recent − allg:Recent | -0.014848 | -4.044190 | -0.023066 | -0.006194 | 134 |
| 6 | exM:Recent − allg:Recent | -0.013553 | -3.691342 | -0.024520 | -0.001167 | 134 |
| 12 | exB:Pooled − season:Pooled | 0.001324 | 0.298440 | 0.000432 | 0.002322 | 134 |
| 12 | exR:Pooled − allg:Pooled | -0.017947 | -3.920194 | -0.027186 | -0.009597 | 134 |
| 12 | exM:Pooled − allg:Pooled | -0.012832 | -2.802860 | -0.025697 | -0.001007 | 134 |
| 12 | exM:Pooled − exB:Pooled | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 134 |
| 12 | exR:Recent − allg:Recent | -0.012549 | -2.841503 | -0.019969 | -0.005660 | 134 |
| 12 | exM:Recent − allg:Recent | -0.009993 | -2.262675 | -0.022487 | 0.001919 | 134 |
| 18 | exB:Pooled − season:Pooled | 0.001271 | 0.244412 | 0.000475 | 0.002123 | 133 |
| 18 | exR:Pooled − allg:Pooled | -0.009867 | -1.911352 | -0.015389 | -0.004598 | 133 |
| 18 | exM:Pooled − allg:Pooled | 0.004994 | 0.967476 | -0.003136 | 0.013101 | 133 |
| 18 | exM:Pooled − exB:Pooled | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 133 |
| 18 | exR:Recent − allg:Recent | -0.008688 | -1.779639 | -0.012951 | -0.004412 | 133 |
| 18 | exM:Recent − allg:Recent | 0.018167 | 3.721307 | 0.008429 | 0.028097 | 133 |

6 个月指定相位 O/E（以下展示 Pooled、Recent；完整四种读出见附表）：

| method | D_6-9 | R_6-9 | R_9-12 |
| --- | --- | --- | --- |
| allg:Pooled | 1.431270 | 0.051308 | 0.382678 |
| allg:Recent | 0.968002 | 0.074233 | 0.540929 |
| exB:Pooled | 4.457723 | 0.097238 | 0.693487 |
| exB:Recent | 3.032278 | 0.136727 | 1.003083 |
| exM:Pooled | 4.457723 | 0.097238 | 0.693487 |
| exM:Recent | 3.032278 | 0.136727 | 1.003083 |
| exR:Pooled | 1.340681 | 0.100290 | 0.679137 |
| exR:Recent | 0.932469 | 0.143828 | 0.978044 |
| season:Pooled | 5.121673 | 0.105741 | 0.676672 |
| season:Recent | 3.459298 | 0.148378 | 0.968097 |

[完整相位 O/E](phase_OE_6m_all.csv)。相位是距离下一次 4 月 30 日的月数，不是 ST 入组后经过的月份。

### 2. 借用与季节组合

| months | pair | difference | relative_pct | CI_low | CI_high | companies |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | sxM:Evidence_param − shift:Evidence_param | -0.013562 | -3.711259 | -0.024774 | -0.001207 | 134 |
| 6 | sxR:Evidence_param − shift:Evidence_param | -0.014766 | -4.040886 | -0.022990 | -0.005838 | 134 |
| 6 | sxM:Evidence_param − allg:Recent | -0.015283 | -4.162689 | -0.026403 | -0.002647 | 134 |
| 6 | sxM:Evidence_param − allg:Pooled | -0.012525 | -3.437259 | -0.022429 | -0.001826 | 134 |
| 6 | sxM:Evidence_param − exM:Recent | -0.001731 | -0.489413 | -0.002777 | -0.000704 | 134 |
| 6 | sxR:Evidence_param − allg:Recent | -0.016488 | -4.490770 | -0.025174 | -0.007638 | 134 |
| 6 | sxR:Evidence_param − exR:Recent | -0.001640 | -0.465402 | -0.002591 | -0.000626 | 134 |
| 12 | sxM:Evidence_param − shift:Evidence_param | -0.010778 | -2.436179 | -0.023354 | 0.000979 | 134 |
| 12 | sxR:Evidence_param − shift:Evidence_param | -0.013050 | -2.949702 | -0.020712 | -0.005844 | 134 |
| 12 | sxM:Evidence_param − allg:Recent | -0.010023 | -2.269478 | -0.022255 | 0.001561 | 134 |
| 12 | sxM:Evidence_param − allg:Pooled | -0.026193 | -5.721199 | -0.036210 | -0.016479 | 134 |
| 12 | sxM:Evidence_param − exM:Recent | -0.000030 | -0.006961 | -0.001212 | 0.001184 | 134 |
| 12 | sxR:Evidence_param − allg:Recent | -0.012295 | -2.783879 | -0.019911 | -0.005309 | 134 |
| 12 | sxR:Evidence_param − exR:Recent | 0.000254 | 0.059310 | -0.001003 | 0.001449 | 134 |
| 18 | sxM:Evidence_param − shift:Evidence_param | 0.017777 | 3.634779 | 0.008056 | 0.027390 | 133 |
| 18 | sxR:Evidence_param − shift:Evidence_param | -0.007926 | -1.620523 | -0.012199 | -0.003668 | 133 |
| 18 | sxM:Evidence_param − allg:Recent | 0.018654 | 3.820967 | 0.009726 | 0.028004 | 133 |
| 18 | sxM:Evidence_param − allg:Pooled | -0.009379 | -1.816900 | -0.023524 | 0.004107 | 133 |
| 18 | sxM:Evidence_param − exM:Recent | 0.000487 | 0.096084 | -0.001856 | 0.002790 | 133 |
| 18 | sxR:Evidence_param − allg:Recent | -0.007048 | -1.443777 | -0.010898 | -0.003085 | 133 |
| 18 | sxR:Evidence_param − exR:Recent | 0.001640 | 0.341948 | -0.000663 | 0.003833 | 133 |
| 6 | sxM:Evidence_param − exR:Recent | -0.000435 | -0.123493 | -0.006354 | 0.006353 | 134 |
| 6 | sxR:Evidence_param − allg:Pooled | -0.013729 | -3.767824 | -0.020319 | -0.006422 | 134 |
| 6 | sxR:Evidence_param − exM:Recent | -0.002935 | -0.830069 | -0.009367 | 0.002991 | 134 |
| 12 | sxM:Evidence_param − exR:Recent | 0.002526 | 0.588754 | -0.004781 | 0.009774 | 134 |
| 12 | sxR:Evidence_param − allg:Pooled | -0.028464 | -6.217431 | -0.035797 | -0.021259 | 134 |
| 12 | sxR:Evidence_param − exM:Recent | -0.002302 | -0.533270 | -0.009703 | 0.005418 | 134 |
| 18 | sxM:Evidence_param − exR:Recent | 0.027342 | 5.702082 | 0.019857 | 0.035136 | 133 |
| 18 | sxR:Evidence_param − allg:Pooled | -0.035082 | -6.795748 | -0.044140 | -0.025373 | 133 |
| 18 | sxR:Evidence_param − exM:Recent | -0.025216 | -4.979771 | -0.034164 | -0.016426 | 133 |

### 3. 退市分类型

| months | pair | difference | relative_pct | CI_low | CI_high | companies |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | ty:Pooled − exM:Pooled | 0.000311 | 0.088086 | -0.003550 | 0.003741 | 134 |
| 6 | ty:Recent − exM:Recent | 0.000732 | 0.207158 | -0.004307 | 0.005381 | 134 |
| 6 | sty:Evidence_param − sxM:Evidence_param | 0.001724 | 0.489997 | -0.003512 | 0.006474 | 134 |
| 6 | sty:Evidence_param − allg:Recent | -0.013559 | -3.693089 | -0.024252 | -0.001889 | 134 |
| 12 | ty:Pooled − exM:Pooled | 0.000575 | 0.129121 | -0.002809 | 0.003819 | 134 |
| 12 | ty:Recent − exM:Recent | 0.003631 | 0.841080 | -0.001201 | 0.008229 | 134 |
| 12 | sty:Evidence_param − sxM:Evidence_param | 0.003725 | 0.863070 | -0.001017 | 0.008434 | 134 |
| 12 | sty:Evidence_param − allg:Recent | -0.006298 | -1.425996 | -0.019187 | 0.006027 | 134 |
| 18 | ty:Pooled − exM:Pooled | -0.009299 | -1.784093 | -0.014809 | -0.003745 | 133 |
| 18 | ty:Recent − exM:Recent | -0.021735 | -4.292401 | -0.031901 | -0.012282 | 133 |
| 18 | sty:Evidence_param − sxM:Evidence_param | -0.021383 | -4.218805 | -0.030892 | -0.012218 | 133 |
| 18 | sty:Evidence_param − allg:Recent | -0.002729 | -0.559037 | -0.010576 | 0.006105 | 133 |

### 4. 总表与成熟样本

| months | companies | weeks |
| --- | --- | --- |
| 6 | 134 | 7968 |
| 12 | 134 | 6428 |
| 18 | 133 | 4513 |
| 24 | 81 | 3248 |

- [所有方法相对 B-grid：6、12、18、24 个月联合 IBS 差、相对差及区间](all_methods_vs_B_grid_all.csv)。B-grid 自身差为 0。
- [所有方法 6、12、18 个月退市及恢复 O/E](all_methods_OE_all.csv)。
- [分年度联合 IBS 附表](annual_joint_comparisons_all.csv)。
- [分年度、分期限成熟样本数](annual_mature_samples_all.csv)。
- [完整比较，含 24 个月与各相位](comparisons_complete_all.csv)。

24 个月结果采用其自身成熟样本：合并三年口径只有 2023、2024 年；2024on 口径只有 2024 年。2025 年 18 个月实际成熟样本为 52 家公司、201 个公司周。 该有限成熟周样本不能视作完整年度随访表现；各年周数和相位组成见相位报告。

## 2024–2025 年

### 1. 日历季节对比

| months | pair | difference | relative_pct | CI_low | CI_high | companies |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | exB:Pooled − season:Pooled | 0.000644 | 0.188842 | -0.000733 | 0.002127 | 98 |
| 6 | exR:Pooled − allg:Pooled | -0.020239 | -5.644108 | -0.033043 | -0.008544 | 98 |
| 6 | exM:Pooled − allg:Pooled | -0.016955 | -4.728268 | -0.032170 | -0.001685 | 98 |
| 6 | exM:Pooled − exB:Pooled | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 98 |
| 6 | exR:Recent − allg:Recent | -0.019679 | -5.429965 | -0.029082 | -0.010971 | 98 |
| 6 | exM:Recent − allg:Recent | -0.016782 | -4.630618 | -0.031127 | -0.002800 | 98 |
| 12 | exB:Pooled − season:Pooled | 0.001941 | 0.468495 | 0.000818 | 0.003245 | 98 |
| 12 | exR:Pooled − allg:Pooled | -0.025082 | -5.765258 | -0.034974 | -0.015165 | 98 |
| 12 | exM:Pooled − allg:Pooled | -0.018703 | -4.298945 | -0.032656 | -0.004245 | 98 |
| 12 | exM:Pooled − exB:Pooled | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 98 |
| 12 | exR:Recent − allg:Recent | -0.016098 | -3.872623 | -0.023631 | -0.008244 | 98 |
| 12 | exM:Recent − allg:Recent | -0.013113 | -3.154486 | -0.026712 | 0.001583 | 98 |
| 18 | exB:Pooled − season:Pooled | 0.002154 | 0.433289 | 0.001013 | 0.003289 | 97 |
| 18 | exR:Pooled − allg:Pooled | -0.014088 | -2.853968 | -0.019513 | -0.008701 | 97 |
| 18 | exM:Pooled − allg:Pooled | 0.005714 | 1.157612 | -0.004212 | 0.015455 | 97 |
| 18 | exM:Pooled − exB:Pooled | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 97 |
| 18 | exR:Recent − allg:Recent | -0.011068 | -2.407194 | -0.015459 | -0.007026 | 97 |
| 18 | exM:Recent − allg:Recent | 0.025147 | 5.469402 | 0.012465 | 0.037254 | 97 |

6 个月指定相位 O/E（以下展示 Pooled、Recent；完整四种读出见附表）：

| method | D_6-9 | R_6-9 | R_9-12 |
| --- | --- | --- | --- |
| allg:Pooled | 1.511120 | 0.029507 | 0.331291 |
| allg:Recent | 0.986483 | 0.047760 | 0.519992 |
| exB:Pooled | 4.872208 | 0.056555 | 0.571172 |
| exB:Recent | 3.224156 | 0.086456 | 0.904698 |
| exM:Pooled | 4.872208 | 0.056555 | 0.571172 |
| exM:Recent | 3.224156 | 0.086456 | 0.904698 |
| exR:Pooled | 1.418080 | 0.058751 | 0.556744 |
| exR:Recent | 0.953113 | 0.092745 | 0.875835 |
| season:Pooled | 5.611095 | 0.061742 | 0.555663 |
| season:Recent | 3.689156 | 0.094581 | 0.871207 |

[完整相位 O/E](phase_OE_6m_2024on.csv)。相位是距离下一次 4 月 30 日的月数，不是 ST 入组后经过的月份。

### 2. 借用与季节组合

| months | pair | difference | relative_pct | CI_low | CI_high | companies |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | sxM:Evidence_param − shift:Evidence_param | -0.017294 | -4.795536 | -0.031618 | -0.002884 | 98 |
| 6 | sxR:Evidence_param − shift:Evidence_param | -0.019936 | -5.528270 | -0.029883 | -0.010758 | 98 |
| 6 | sxM:Evidence_param − allg:Recent | -0.019085 | -5.265936 | -0.033720 | -0.004583 | 98 |
| 6 | sxM:Evidence_param − allg:Pooled | -0.015250 | -4.252870 | -0.028027 | -0.002554 | 98 |
| 6 | sxM:Evidence_param − exM:Recent | -0.002302 | -0.666166 | -0.003585 | -0.000989 | 98 |
| 6 | sxR:Evidence_param − allg:Recent | -0.021727 | -5.995049 | -0.031716 | -0.012587 | 98 |
| 6 | sxR:Evidence_param − exR:Recent | -0.002048 | -0.597530 | -0.003277 | -0.000806 | 98 |
| 12 | sxM:Evidence_param − shift:Evidence_param | -0.014194 | -3.400822 | -0.028204 | 0.000524 | 98 |
| 12 | sxR:Evidence_param − shift:Evidence_param | -0.016818 | -4.029570 | -0.024799 | -0.008749 | 98 |
| 12 | sxM:Evidence_param − allg:Recent | -0.012522 | -3.012335 | -0.026483 | 0.001872 | 98 |
| 12 | sxM:Evidence_param − allg:Pooled | -0.031884 | -7.328785 | -0.042561 | -0.020242 | 98 |
| 12 | sxM:Evidence_param − exM:Recent | 0.000591 | 0.146781 | -0.000811 | 0.002171 | 98 |
| 12 | sxR:Evidence_param − allg:Recent | -0.015146 | -3.643612 | -0.022870 | -0.007311 | 98 |
| 12 | sxR:Evidence_param − exR:Recent | 0.000952 | 0.238237 | -0.000616 | 0.002606 | 98 |
| 18 | sxM:Evidence_param − shift:Evidence_param | 0.025052 | 5.421665 | 0.013006 | 0.037188 | 97 |
| 18 | sxR:Evidence_param − shift:Evidence_param | -0.009760 | -2.112288 | -0.014175 | -0.005719 | 97 |
| 18 | sxM:Evidence_param − allg:Recent | 0.027335 | 5.945218 | 0.016105 | 0.038477 | 97 |
| 18 | sxM:Evidence_param − allg:Pooled | -0.006497 | -1.316288 | -0.024733 | 0.010928 | 97 |
| 18 | sxM:Evidence_param − exM:Recent | 0.002188 | 0.451142 | -0.000255 | 0.004807 | 97 |
| 18 | sxR:Evidence_param − allg:Recent | -0.007477 | -1.626151 | -0.011395 | -0.003546 | 97 |
| 18 | sxR:Evidence_param − exR:Recent | 0.003591 | 0.800308 | 0.001157 | 0.006102 | 97 |
| 6 | sxM:Evidence_param − exR:Recent | 0.000594 | 0.173447 | -0.008131 | 0.009284 | 98 |
| 6 | sxR:Evidence_param − allg:Pooled | -0.017892 | -4.989780 | -0.024843 | -0.010956 | 98 |
| 6 | sxR:Evidence_param − exM:Recent | -0.004945 | -1.430681 | -0.013773 | 0.003804 | 98 |
| 12 | sxM:Evidence_param − exR:Recent | 0.003576 | 0.894945 | -0.005171 | 0.013081 | 98 |
| 12 | sxR:Evidence_param − allg:Pooled | -0.034508 | -7.931967 | -0.042488 | -0.026860 | 98 |
| 12 | sxR:Evidence_param − exM:Recent | -0.002033 | -0.505057 | -0.012555 | 0.007036 | 98 |
| 18 | sxM:Evidence_param − exR:Recent | 0.038403 | 8.558430 | 0.028834 | 0.048123 | 97 |
| 18 | sxR:Evidence_param − allg:Pooled | -0.041309 | -8.368714 | -0.053945 | -0.030013 | 97 |
| 18 | sxR:Evidence_param − exM:Recent | -0.032624 | -6.727593 | -0.044008 | -0.020944 | 97 |

### 3. 退市分类型

| months | pair | difference | relative_pct | CI_low | CI_high | companies |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | ty:Pooled − exM:Pooled | -0.000036 | -0.010417 | -0.005583 | 0.005166 | 98 |
| 6 | ty:Recent − exM:Recent | 0.000369 | 0.106893 | -0.006924 | 0.007022 | 98 |
| 6 | sty:Evidence_param − sxM:Evidence_param | 0.001731 | 0.504158 | -0.005801 | 0.008556 | 98 |
| 6 | sty:Evidence_param − allg:Recent | -0.017354 | -4.788326 | -0.030320 | -0.004110 | 98 |
| 12 | ty:Pooled − exM:Pooled | 0.000508 | 0.121982 | -0.004185 | 0.005190 | 98 |
| 12 | ty:Recent − exM:Recent | 0.004544 | 1.128708 | -0.002061 | 0.010847 | 98 |
| 12 | sty:Evidence_param − sxM:Evidence_param | 0.004648 | 1.152931 | -0.002026 | 0.011003 | 98 |
| 12 | sty:Evidence_param − allg:Recent | -0.007874 | -1.894134 | -0.021561 | 0.008603 | 98 |
| 18 | ty:Pooled − exM:Pooled | -0.012907 | -2.584803 | -0.019903 | -0.005380 | 97 |
| 18 | ty:Recent − exM:Recent | -0.030115 | -6.210085 | -0.042619 | -0.017033 | 97 |
| 18 | sty:Evidence_param − sxM:Evidence_param | -0.029529 | -6.061940 | -0.041350 | -0.016751 | 97 |
| 18 | sty:Evidence_param − allg:Recent | -0.002194 | -0.477117 | -0.012902 | 0.008541 | 97 |

### 4. 总表与成熟样本

| months | companies | weeks |
| --- | --- | --- |
| 6 | 98 | 5196 |
| 12 | 98 | 3798 |
| 18 | 97 | 2051 |
| 24 | 45 | 1081 |

- [所有方法相对 B-grid：6、12、18、24 个月联合 IBS 差、相对差及区间](all_methods_vs_B_grid_2024on.csv)。B-grid 自身差为 0。
- [所有方法 6、12、18 个月退市及恢复 O/E](all_methods_OE_2024on.csv)。
- [分年度联合 IBS 附表](annual_joint_comparisons_2024on.csv)。
- [分年度、分期限成熟样本数](annual_mature_samples_2024on.csv)。
- [完整比较，含 24 个月与各相位](comparisons_complete_2024on.csv)。

24 个月结果采用其自身成熟样本：合并三年口径只有 2023、2024 年；2024on 口径只有 2024 年。2025 年 18 个月实际成熟样本为 52 家公司、201 个公司周。 该有限成熟周样本不能视作完整年度随访表现；各年周数和相位组成见相位报告。

## 5. 训练期季节、混合权重、风险比和类型来源

[逐年半月季节曲线数值](season_profiles.csv)，每个半月为 1–15 日或 16 日至月末；下限固定 1%。

虚线为 shift 组合；重叠曲线保留，表示相同季节因子在不同借用方案中复用。

![2023 年半月季节曲线](figures/season_profiles_2023.png)

![2024 年半月季节曲线](figures/season_profiles_2024.png)

![2025 年半月季节曲线](figures/season_profiles_2025.png)

| variant | year | window_start | window_end | mix_weight | window_delistings_weighted | note |
| --- | --- | --- | --- | --- | --- | --- |
| exact_mix | 2023 | 2020-01-01 | 2022-12-31 | 1.000000 | 18.552278 | profile likelihood |
| exact_mix | 2024 | 2021-01-01 | 2023-12-31 | 1.000000 | 25.805491 | profile likelihood |
| exact_mix | 2025 | 2022-01-01 | 2024-12-31 | 1.000000 | 40.713622 | profile likelihood |
| shift_exact_mix | 2023 | 2020-01-01 | 2022-12-31 | 1.000000 | 18.552278 | profile likelihood |
| shift_exact_mix | 2024 | 2021-01-01 | 2023-12-31 | 1.000000 | 25.805491 | profile likelihood |
| shift_exact_mix | 2025 | 2022-01-01 | 2024-12-31 | 1.000000 | 40.713622 | profile likelihood |

窗口按训练 landmark（observed_at）日期划分，事件标签沿用该部署年的结局截止。window_delistings_weighted 为程序使用的加权事件质量，并非独立企业数。以下同时给出该窗口中的独立企业和周数：

| year | window_company_count | window_week_count | delisting_company_count | delisting_week_count | weighted_delisting_mass |
| --- | --- | --- | --- | --- | --- |
| 2023 | 183 | 12421 | 21 | 1544 | 18.552278 |
| 2024 | 204 | 11779 | 34 | 1828 | 25.805491 |
| 2025 | 194 | 10777 | 54 | 1979 | 40.713622 |

| variant | year | delisting | recovery | delisting_trading | delisting_is_other_type |
| --- | --- | --- | --- | --- | --- |
| shift_exact_mix | 2023 | 2.028949 | 0.716058 | — | False |
| shift_exact_mix | 2024 | 1.836686 | 0.643028 | — | False |
| shift_exact_mix | 2025 | 2.846115 | 0.551588 | — | False |
| shift_exact_recovery | 2023 | 1.929229 | 0.716058 | — | False |
| shift_exact_recovery | 2024 | 1.921032 | 0.643028 | — | False |
| shift_exact_recovery | 2025 | 3.144061 | 0.551588 | — | False |
| shift_typed | 2023 | 2.176368 | 0.716058 | 1.570329 | True |
| shift_typed | 2024 | 2.008200 | 0.643028 | 1.485020 | True |
| shift_typed | 2025 | 1.889125 | 0.551588 | 4.877052 | True |

typed 内部将退市拆为非交易类与交易类：非交易类退市与恢复使用季节因子，交易类退市的季节因子固定为 1。评分时两类退市合并为总退市 D，继续与恢复 R、尚无首事件 S 作相同三状态比较。typed 的 delisting 列对应非交易类，delisting_trading 对应交易类；未分类型运行的 delisting 对应全部退市。某原因一侧无事件时，沿用补丁的风险比 1 回退。

| deployment_year | companies | trading | other | unknown_mapped_other |
| --- | --- | --- | --- | --- |
| union | 68 | 31 | 37 | 2 |
| 2023 | 28 | 7 | 21 | 2 |
| 2024 | 43 | 13 | 30 | 2 |
| 2025 | 68 | 31 | 37 | 2 |

分类采用既有 reviewed 台账 causes443.csv 的 model_cause，并用 unknown_reason、evidence_date 和原始公告摘录核对。交易类映射 trading；财务、规范、重大违法、主动退市、合并等及无法判定者映射 other。三个训练期合并 68 家公司全部匹配，68 份原始字节片段哈希一致，各部署年只纳入此前已发生退市且证据日期在截止前的公司；2 家无法判定者归 other。复用了既有公告核验记录，没有重新逐一下载所有原网页。公司类型 CSV 与逐公司溯源仅留 Lemon。

实现边界：补丁使用 365 日参考日历，2 月 29 日映射为 2 月 28 日。每日季节曲线用于精确计算该参考日历下的暴露和 30 日区间平均因子；预测区间内仍使用平均后的常数风险率，不能将此表述为任意时刻的逐日真实日历风险积分完全相同。二阶重构按固定日历相位核验，不额外主张将日历相位也纳入输入后的总体交互阶数。

## 6. 核验、作业与执行记录

| variant | status | min_objective_advantage | baseline_score_max_error | max_reconstruction_error | q_max |
| --- | --- | --- | --- | --- | --- |
| exact_both | passed | -7.355228e-16 | 2.220446e-16 | 2.775558e-15 | 2 |
| exact_recovery | passed | -6.661338e-16 | 2.220446e-16 | 2.775558e-15 | 2 |
| exact_mix | passed | -7.355228e-16 | 2.220446e-16 | 2.775558e-15 | 2 |
| shift_exact_mix | passed | -6.245005e-17 | 2.220446e-16 | 2.775558e-15 | 2 |
| shift_exact_recovery | passed | -2.220446e-16 | 2.220446e-16 | 2.775558e-15 | 2 |
| typed | passed | -6.661338e-16 | 2.220446e-16 | 3.108624e-15 | 2 |
| shift_typed | passed | -6.245005e-17 | 2.220446e-16 | 2.775558e-15 | 2 |

基准评分最大绝对差列直接记录原核验结果；它反映浮点数值一致性，不表示输出逐字节相同。完整概率非负、CIF 增量、概率和误差及相位数量见 required_checks.json。

求解器合成自检（selftest）与真实冻结结果回归核验（regression）均 passed；回归核验重拟合 2024 年 frozen、all_global、step2_leaf、step2_shift、step2_season，并检查不变方法逐周评分。合成自检数值不作为企业实证结果。各运行的 verification、score_summary_checks、full_entrypoint 均 passed；目标优势最小值满足原阈值 −1e−9。未运行 oracle_check.py。365 个日历相位检查概率相容，12 个月首日相位检查原精确二阶分解重构。

67 份冻结输入和全部 1843 个受保护文件前后哈希一致；私有退市类型 CSV 也与生成时哈希一致。原 models/、冻结运行和已发布结果未变。

| variant | job_id | status | exit_code | runtime | StartTime_New_York | EndTime_New_York |
| --- | --- | --- | --- | --- | --- | --- |
| exact_both | 2918 | COMPLETED | 0:0 | 00:25:06 | 2026-12-03T07:14:58-05:00 | 2026-12-03T07:40:04-05:00 |
| exact_recovery | 2919 | COMPLETED | 0:0 | 00:24:32 | 2026-12-03T07:40:04-05:00 | 2026-12-03T08:04:36-05:00 |
| exact_mix | 2920 | COMPLETED | 0:0 | 00:24:49 | 2026-12-03T08:04:36-05:00 | 2026-12-03T08:29:25-05:00 |
| shift_exact_mix | 2921 | COMPLETED | 0:0 | 00:24:30 | 2026-12-03T08:29:25-05:00 | 2026-12-03T08:53:55-05:00 |
| shift_exact_recovery | 2922 | COMPLETED | 0:0 | 00:24:22 | 2026-12-03T08:53:55-05:00 | 2026-12-03T09:18:17-05:00 |
| typed | 2923 | COMPLETED | 0:0 | 00:25:23 | 2026-12-03T09:18:17-05:00 | 2026-12-03T09:43:40-05:00 |
| shift_typed | 2924 | COMPLETED | 0:0 | 00:26:01 | 2026-12-03T09:43:40-05:00 | 2026-12-03T10:09:41-05:00 |
| compare | 2925 | COMPLETED | 0:0 | 00:06:11 | 2026-12-03T10:09:41-05:00 | 2026-12-03T10:15:52-05:00 |

实验作业无失败、无重跑。按给定 Slurm 入口运行七组及 compare；附加相位汇总仅补齐用户明确要求但入口 PAIRS 未列出的三个对比，使用同一 phase_report.py、同一公司权重和随机种子，没有新增模型或更换取样口径。

运行期间 Oliver 执行连接曾中断一次（exec-server transport disconnected）；重新连接后确认 Lemon 监测进程持续运行、快照及时更新且未记录实验失败。没有重新提交作业或修改数值代码，详见 connection_incidents.json。

准备阶段记录：数据插件隧道不可达，改用授权本地数据；一次本地查看命令目录错误已纠正；原始 BDT 文本不是规则 CSV，通用 CSV 解析失败后未跳过或修补记录，改用既有台账并核对原始字节片段。以上均发生在实验前。数值代码、ρ、季节下限、半月分箱及 3 年混合窗口未改变。

[执行与汇总代码说明](execution_code/EXECUTION_README_ZH.md)；[实际 Python、依赖和 Slurm 环境](execution_environment.json)。

[汇总处理命令与耗时](postprocess.json)；[汇总处理完整日志](run_records/postprocess_log.txt)。

交付检查补记：全部计算及报告生成完成后，Oliver 执行连接再次中断；已重新连接并恢复只读检查。两次连接中断均未导致实验重提、重跑或数值代码修改。第二次记录见 [交付阶段连接记录](run_records/delivery_connection_incident.json)。
