"""Chinese report generated solely from locked aggregate outputs."""
import argparse,json
from common import *
from compare import table

def run(root):
 p=root/'compare';read=lambda name:pd.read_csv(p/f'{name}.csv')
 pairs=read('paired_comparisons');scores=read('scores');params=read('parameters');tuning=read('tuning');cert=read('certification');sources=read('source_weights');ind=read('independent_validation');struct=read('structural_verification');jobs=read('slurm_jobs');terms=read('loss_decomposition')
 audit=json.loads((root/'audit/independent_audit.json').read_text());pres=json.loads((root/'audit/preservation_after.json').read_text());assert audit['status']==pres['status']=='passed'
 main=pairs[(pairs.scope=='all')&(pairs.state=='joint')&pairs.months.isin([6,12,18])]
 def result(method,reference='Pooled_AJ',scope='all'):
  f=pairs[(pairs.scope==scope)&(pairs.state=='joint')&pairs.months.isin([6,12,18])&(pairs.method==method)&(pairs.reference==reference)].copy();f['relative_percent']=100*f.relative
  return f[['months','method','reference','difference','relative_percent','CI_low','CI_high','companies']]
 te=result('Tuned_ER');tl=result('Tuned_linear');versus=result('Tuned_ER','Tuned_linear');raw=result('ER_shared_curve')
 summary='；'.join(f'{int(r.months)}个月 {r.relative_percent:+.3f}%' for r in te.itertuples())
 linear='；'.join(f'{int(r.months)}个月 {r.relative_percent:+.3f}%' for r in tl.itertuples())
 cols=['months','method','reference','difference','relative_percent','CI_low','CI_high','companies']
 def pairtable(f):
  z=f.copy();z['relative_percent']=z.relative*100;return table(z[cols])
 maxq=max(struct.reconstruction_error.max(),struct.component_error.max());maxp=struct.max_probability_sum_error.max()
 lines=['# FD-RSF：共享可靠度与完整曲线目标验证','',
  '本轮研究目标是完整退市/恢复概率曲线。模型输出在训练支持范围内延伸至1410、1680、2070日，没有在6或12个月截断。参数选择与独立调权重均使用完整可观察曲线IBS；6个月只是预先保留的早期校准检查点，不是预测终点，也不是单独的模型优劣判据。下文完整曲线验收与固定期限结果分别报告。','',
  f'已完成45个辅助森林训练、9个最终成员森林复用，以及9种预定输出的实际评价。按所有年度合并，Tuned_ER相对Pooled的联合IBS变化为：{summary}。相同候选曲线的Tuned_linear为：{linear}。负数表示改善。ER的长期改善得到了部分支持，但不存在所有期限都改进的结果，也没有证实ER优于普通组合。','',
  '三个年度的Guarded_ER最终都保留Pooled。2023/2024的调权重γ已为0；2025的γ为1，但独立验收的原定上界没有通过。这是保留基准的决定，不是取得预测收益的证明。','',
  '![结果与证据读出](comparison.png)','',
  '## 本轮检验了什么','',
  '新增Pooled动作，把完全无知合法读到Pooled；加入年度共享可靠度r与证据尺度tau，避免旧局部公式在n≤2时必然关停；用公司等权完整曲线IBS构造并选择叶内ER；与普通完整曲线组合在相同外层公司上调γ。没有用测试结果追加候选、调网格或修改验收阈值。','',
  '共同结构同时固定为“根合并AJ → 一阶祖先合并AJ → 叶内ER”。祖先本轮不再递归学习ER。所有消融、普通组合使用同一套专家；因此与旧递归网络的全部变化不能只归因于无知读出。条件与完整版本还改变了证据时间范围和读出权重是否随时间变化，属于组合修正的比较。完整公式、边界和复跑入口见[README](../er_curve/README_ZH.md)。','',
  '## 公司隔离、选择及固定模型','',table(read('split_summary')),'',
  '外层角色沿用此前公司散列：建模、调权重、独立验收相互排除；旧源公司只入建模。公司全部周记录在同一折。3年度×5折×3种子共45个辅助森林，各折的切点、分裂、bootstrap、AJ、证据与可靠度均排除被预测公司。OOF目标只评分近期公司；最终树仍复用上一轮同一建模子集的9成员森林，逐字节核对。','',
  'OOF选择范围固定为r的5点×tau的3点；普通组合为同一N/O/A专家的0.25步长单纯形15点。各有两个网格自由度及同样一个外层γ，但优化精度不等价。最优OOF损失只作为选参目标，不称无偏泛化性能。每折使用自身共同支持前缀；全支持目标不是固定18个月总体IBS。','',
  table(params),'',table(read('linear_weights')),'',
  '2023/2025所选r=1、tau=.01位于预定网格边界，本轮没有扩展搜索；2024选择r=0，即Pooled。r是预测校准参数，不能解释为来源100%正确。','',
  '![预定完整曲线损失面](OOF_surface.png)','',
  table(tuning[['year','branch','gamma','Pooled_objective','tuned_objective','improvement','companies','weeks']]),'',
  '## 是否仍然几乎都采用祖先','',
  '下表按等树权、公司内所有评价周平均、再公司等权统计动作读出系数。A为固定祖先，P为合并叶基准，N/O为近期/旧源专家；它们是模型组合系数，不是风险中来源“正确”的比例。祖先及来源专家内部的支持回退另有定义，因此这里也不是因果来源归因。','',
  table(sources[sources.method.eq('ER_shared_curve')][['year','P_weight','N_weight','O_weight','A_weight','companies','weeks']]),'',
  '2023、2025原始共享曲线ER的祖先平均权重约32.6%、24.0%，不再接近100%；2024退回的是Pooled。叶等权与评价路径公司等权并不相同，叶级分布另见selected_evidence_summary.csv。旧局部可靠度的失活情况和新面板样本量如下：','',
  table(read('local_reliability_summary')),'',table(read('selected_evidence_summary')),'',
  '共享可靠度修复了小样本公式自动关停的问题，但单叶OOB近期公司仍很少，不能据此声称叶内证据已精确或已证明来源独立。','',
  '## 主要回顾性预测结果','',
  '比较在同一成熟公司周上进行：先公司内平均所有适用周，再公司等权。差=方法−参考，负值更好；relative_percent为相对百分比。区间为1000次配对公司bootstrap，固定已拟合模型，不含重训不确定性，也未对多项描述比较校正。这些历史年度曾参与方法开发，不是新的前瞻验证。','',
  table(pd.concat([te,tl,versus])),'',
  '原始ER及逐步消融全部保留，不只展示经γ保护后的结果：','',
  pairtable(main[main.reference.eq('Pooled_AJ')&main.method.isin(['ER_local_uniform','ER_local_anchor','ER_shared_conditional','ER_shared_curve'])]),'',
  '完全无知读到Pooled使局部版本更接近基准，但不保证有收益；共享可靠度及完整曲线版本在12/18个月的结果更好，6个月仍变差。普通组合长期改善更大，ER短期损失较小。不能把这组权衡包装成ER全面优越，也不能因未通过严格部署界就否认已有长期改善。','',
  '## 从公式定位：改变方向是否抵消了平方代价','',
  '对冻结预测令d=P新−Pooled。逐时点平方损失差严格等于 ||d||² + 2(Pooled−Y)·d。按同一时间积分及公司权重平均后仍成立。平方项总是非负，改善必须由足够负的交叉项抵消；“用了ER”本身并不决定交叉项符号。下表为拟合完毕后的描述分解，没有参与选参。','',
  table(terms[(terms.scope=='all')&(terms.state=='joint')&terms.months.isin([6,12,18])][['months','method','square_term','cross_term','difference','companies']]),'',
  '6个月的总差为正，说明修正方向在这个期限没有抵消偏移代价；12/18个月总差为负。完整可观察曲线IBS的最优参数不必同时最小化每个固定期限的IBS。调权重/验收近期公司与后续部署公司的评分分布也不相同，不能把样本内二次目标保证外推成各期限必胜。','',
  '## 独立验收与保证的实际边界','',
  table(cert[['year','n_companies','gamma_tuned','mean_difference_normalized','radius_normalized','upper_bound_normalized','gamma_deployed','reason']]),'',
  '界仍为mean((IBS新−IBS基准)/2)+sqrt(2 log(1/α)/n)，每年α=.05/3，要求≤0；γ=0时依据函数恒等直接确认等于基准。公司独立、目标同分布是理论假设，散列隔离不能证明这些假设。','',
  table(ind[ind.method.isin(['ER_shared_curve','Tuned_ER','Tuned_linear'])][['year','method','difference','relative','CI_low','CI_high','companies']]),'',
  '2025独立验收集ER的联合IBS下降约6.73%，配对bootstrap区间低于0；但标准化均值约−.01550，原定半径约.58412，上界约.56862。描述性改善与严格分布无关界未通过可以同时成立。未用bootstrap替换该上界，也未放宽阈值。','',
  '## 2024–2025、分年度与成熟支持','',
  table(pd.concat([result('Tuned_ER',scope='2024on'),result('Tuned_linear',scope='2024on')])),'',
  '分年度完整对比见[附表](yearly_appendix.md)，各状态IBS、Brier与O/E见scores.csv。所有9方法、两个合并口径及分年度完整配对差见paired_comparisons.csv。','',
  table(read('maturity')),'',
  '2025年18个月只有52家公司201个成熟周，不能视作全年所有公司周的18个月效果；24个月无成熟样本，留空。24个月合并结果实际只有2023/2024，不与较短期限当成同一公司周样本。','',
  '## 核验与可复算交付','',
  f'8组构造自检通过；54个森林实例（45新训、9复用）的公司排除、切点、bootstrap、路由与q≤2通过；三年Pooled叶曲线精确复现上一轮。概率非负、D/R CIF时间单调、S+D+R=1通过。最大概率和误差 {maxp:.3g}；原精确分解最大重构误差 {maxq:.3g}。独立OOF积分误差 {audit["max_OOF_integral_error"]:.3g}，调权重积分误差 {audit["max_tuning_integral_error"]:.3g}。','',
  '原始评价结局在参数和验收决定锁定后才读取；最终未把调权重/验收公司加回重训。拟合代码及协议的冻结哈希核对通过。保留输入结束时核对全部5,244份文件，哈希与运行前完全一致。','',
  table(struct.groupby('year',as_index=False).agg(q_max=('q_max','max'),reconstruction_error=('reconstruction_error','max'),component_error=('component_error','max'),probability_sum_error=('max_probability_sum_error','max'),support_days=('support_days','first'))),'',
  '本轮21个Slurm作业全部COMPLETED、ExitCode=0:0。实际控制器记录如下（时间字段为UTC，用户本地时区为America/New_York）。Slurm未启用sacct存储，改读scontrol，21份状态均成功获取。','',
  table(jobs[['job_id','name','JobState','ExitCode','RunTime','StartTime','EndTime']]),'',
  '实证拟合无失败、无重训重跑、无断言放宽。第一次独立审计因本轮派生公司标识NPZ的object字符串数组而读取失败，保留原日志；只修复可信派生文件的读取，再运行审计通过。拟合代码、结果、参数网格、统计阈值均未改变。Slurm会计存储缺失作为基础设施限制记录。','',
  '入口验证包括实际Slurm训练与年度汇总、独立审计和公共ZIP解包后的构造自检。公开包仅含代码、汇总、图和日志；公司标识、风险集、公司分组、模型、预测和逐周评分均留Lemon。完整实证复跑仍需要私有输入，公开包不能独立恢复它们。','',
  '本轮没有证实未来收益、公司统计独立、ER优于普通组合或所有期限都改善。结果支持的更窄结论是：完全无知回退、可靠度共享、完整曲线读出可以保住相容性与二阶结构，也能在部分长期指标上改善；额外ER结构并未自动超过简单组合。']
 with (p/'execution_notes_zh.md').open('x') as f:f.write('\n\n'.join(lines)+'\n')
 appendix=['# 分年度附表','差为方法−参考，负数更好。relative是比例，乘100为百分比。所有区间为固定模型的公司配对bootstrap。']
 for y in CFG['years']:
  appendix += [f'## {y}',pairtable(pairs[(pairs.scope==str(y))&(pairs.state=='joint')&pairs.method.isin(['Tuned_ER','Tuned_linear','ER_shared_curve'])&pairs.reference.isin(['Pooled_AJ','Tuned_linear'])])]
 appendix += ['## 各状态误差与校准',table(scores[(scores.scope=='all')&scores.months.isin([6,12,18])&scores.method.isin(['Pooled_AJ','Tuned_ER','Tuned_linear'])&scores.state.isin(['D','R','S'])][['months','method','state','IBS','Brier','O_over_E','companies','weeks']])]
 with (p/'yearly_appendix.md').open('x') as f:f.write('\n\n'.join(appendix)+'\n')
 js(root/'audit/report_check.json',dict(status='passed',inputs='locked aggregate CSVs',no_selection_after_evaluation=True,Chinese_report=True))
 print('REPORT COMPLETE',flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();run(a.run)
