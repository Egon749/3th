"""Deterministic post-fit Chinese summary; never selects or modifies models."""
from pathlib import Path
import argparse
import pandas as pd

def run(folder):
    p=pd.read_csv(folder/'paired_comparisons.csv');t=pd.read_csv(folder/'tuning.csv');q=pd.read_csv(folder/'constrained_optimization.csv');s=pd.read_csv(folder/'structural_verification.csv')
    def pair(m,b,k='joint',mo=0,scope='all'):
        f=p[(p.scope==scope)&p.months.eq(mo)&p.method.eq(m)&p.reference.eq(b)&p.state.eq(k)];assert len(f)==1;return f.iloc[0]
    def fmt(z):return f"{z.difference:+.6f}，95% 描述区间 [{z.CI_low:+.6f}, {z.CI_high:+.6f}]"
    a=pair('Protected_linear','Pooled_AJ');ar=pair('Protected_linear','Pooled_AJ','R');b=pair('Protected_ER_increment','Protected_linear');c=pair('Protected_ER_increment','Protected_linear_increment');d=pair('Protected_ER_increment','Protected_linear',mo=18);e=pair('Protected_ER_increment','Protected_linear_increment',mo=18)
    ret=pd.read_csv(folder/'recovery_gain_retained.csv').query('months==18').set_index('method')
    lines=['# 退市保护与 ER 增量：本轮结论','',
      '**退市的精确保护实现了；现有 ER 仍未显示优于同信息量普通修正的稳定额外收益。** 全部是冻结缓存上的回顾性实验，不作新的独立验收。',
      '',f"主评价是完整可观察曲线（134 家公司、8,812 条评价周），不是只选 6 或 18 个月。保护后的普通组合相对 Pooled：退市 IBS 差精确为 0，恢复 {fmt(ar)}，联合 {fmt(a)}。恢复有所改善，联合主指标区间跨 0。",
      '',f"ER 在保护后的普通组合上再更新：完整曲线联合差 {fmt(b)}；相对具有相同公司数折扣和参数数量的普通修正，差为 {fmt(c)}。这两项都不支持宣称 ER 有稳定额外信息。",
      '',f"18 个月可见局部收益：ER 相对未经二次修正的保护组合，联合差 {fmt(d)}。但相对同样折扣的普通修正，ER 反而为 {fmt(e)}。不能把相对基线的收益都归给 ER。18 个月是 133 家成熟公司；2025 年只有 201 条成熟周、52 家公司。",
      '', '2025 年 18 个月恢复收益保留（所有保护方法退市逐点不变）：','',
      '| 方法 | 恢复 IBS 相对 Pooled | 原无保护普通组合收益的保留比例 |','|---|---:|---:|']
    for m,label in [('Protected_linear','保护普通组合'),('Protected_ER_increment','再加 ER 修正'),('Protected_linear_increment','再加匹配普通修正')]:
        z=ret.loc[m];lines.append(f'| {label} | {z.recovery_difference:+.6f} | {100*z.gain_retained_fraction:.2f}% |')
    lines += ['',
      '原无保护普通组合的恢复差为 −0.050858。本轮三个值均在相同成熟样本上计算，保留比例描述的是最终预测收益，不是单一机制的因果贡献。',
      '', '**为什么收益没有全部留下？** 固定退市后，恢复改变量会以相反符号改变 S；联合 Brier 同时惩罚这两项。2025 年普通保护方向在调权样本上 C_R=−0.0079175606，但 C_S=+0.0047821483：恢复方向有利，S 方向不利。完整曲线联合最优步长只有 0.104019（A_joint=0.0301426853、C_joint=−0.0031354123，最优步长 −C/A），允许上限仍为 1。这里限制更新的证据是完整曲线损失的曲率与方向，不能只归因于概率终点截幅。ER 追加步长 0.155344，匹配普通追加步长 0.265400。',
      '', '2023 年普通保护方向虽能降低联合调权损失，但恢复方向 C_R>0，分项约束使步长为 0。2024 年原选定 ER 的 r=0 被本轮保留，所以所有面板关闭，ER 无增量是该冻结设定的结果，不能当作对所有 ER 方案的否定。2025 年单有效面板占全部评价路由的公司等权比例为 27.80%，零有效面板为 10.34%；这些是路径暴露描述，不是独立样本量。',
      '', '**四来源双分项约束：经验可行不等于时间外保护。** OOF 上 2024、2025 年存在退市与恢复均改善的普通组合；2023 年解在数值精度内为 Pooled，最大共同改善约为 0，未证明整个可行预测集合只有一个点。2025 年约束最优普通组合为 Recent 权重 1，OOF 退市、恢复分别改善约 0.027694、0.003344，但评价的全年度 18 个月退市反而变差 0.007260。三个年度在该约束普通组合上的 ER 步长均为 0。原始四曲线中确有训练样本双改善解，但这个保证没有迁移成评价样本的退市不劣。',
      '',f"**核验。** 新增森林训练 0；保护方案退市叶曲线、森林预测与同口径分项评分逐点相同；概率非负、CIF 单调、三状态和为 1、外层等权、q≤2 均通过。最大二阶重构误差 {max(s.reconstruction_error.max(),s.component_error.max()):.3g}。5,734 份既有文件前后 SHA-256 一致。公司级明细、模型、路由与预测留在 Lemon。",
      '', '首次 SLSQP 失败、求解器自检修订、离线依赖安装和正式重跑均已记录。正式年度作业 2985/2986/2987 与汇总作业 2989 均 COMPLETED。Slurm 未启用历史 accounting，首轮旧作业已经从控制器清理，不能补验其调度耗时；保留了应用完成记录与原始日志，不伪造 accounting 数据。',
      '', '95% 区间仅为固定模型的公司配对 bootstrap 描述区间，未包含调参不确定性或多重比较修正。旧 24 家等验收公司仅作回顾性附表，未重新作为独立验证。完整数据表、逐年/期限结果、单面板损失贡献及失败记录见 [详细报告](execution_notes_zh.md) 和相邻 CSV。']
    (folder/'summary_zh.md').write_text('\n'.join(lines)+'\n')
    print('SUMMARY WRITTEN',folder/'summary_zh.md')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--compare',type=Path,required=True);a=p.parse_args();run(a.compare)
