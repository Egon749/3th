"""Chinese result-first report; all charts use aggregate outputs only."""
from core import *
import base64,sys,html
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def run(out):
    out=Path(out);(out/'figures').mkdir(exist_ok=True);(out/'deliverables').mkdir(exist_ok=True)
    scores=pd.read_csv(out/'results/main_18_months.csv',dtype={'year':str});pairs=pd.read_csv(out/'results/paired_differences.csv',dtype={'year':str})
    p=pairs[(pairs.months==18)&(pairs.metric=='IBS')];coverage=pd.read_csv(out/'results/coverage.csv');a=pd.read_csv(out/'results/effective_coefficient_summary.csv')
    tb=pd.read_csv(out/'results/time_band_contributions.csv');ct=pd.read_csv(out/'results/coverage_time.csv');checks=pd.read_csv(out/'results/structural_verification.csv')
    curve=pd.read_csv(out/'results/curves.csv');order=['2023','2024','2025','all'];colors={'Recent':'#d98c25','Pooled':'#8494a7','Fixed':'#3f8b74','Evidence_param':'#ae3560','B-grid':'#476b9c'}
    fig,axes=plt.subplots(3,2,figsize=(12,11),sharex=True)
    for i,y in enumerate([2023,2024,2025]):
        for j,state in enumerate(['D','R']):
            ax=axes[i,j]
            for method,col in colors.items():
                f=curve[(curve.year==y)&(curve.state==state)&(curve.method==method)]
                ax.plot(f.fraction_of_18_calendar_months,f.predicted,label=method,color=col,lw=2 if method=='Evidence_param' else 1.4)
            f=curve[(curve.year==y)&(curve.state==state)&(curve.method=='Evidence_param')]
            ax.plot(f.fraction_of_18_calendar_months,f.observed,'k--',label='Observed',lw=2)
            ax.set(title=f'{y} | '+('Delisting' if state=='D' else 'Recovery'),ylabel='Company-equal probability',ylim=(0,1));ax.grid(alpha=.2)
            if i==2:ax.set_xlabel('Fraction of each 18-calendar-month horizon')
    axes[0,0].legend(fontsize=8,ncol=2);fig.tight_layout();fig.savefig(out/'figures/predicted_observed.png',dpi=170);fig.savefig(out/'figures/predicted_observed.svg');plt.close(fig)
    f=p[(p.reference=='Fixed')&(p.state=='joint')].set_index('year').loc[order]
    fig,ax=plt.subplots(figsize=(8,3.3));ax.axvline(0,color='#888',lw=1)
    ax.errorbar(f.difference,np.arange(4),xerr=np.vstack([f.difference-f.CI_low,f.CI_high-f.difference]),fmt='o',capsize=4,color=colors['Evidence_param'])
    ax.set(yticks=np.arange(4),yticklabels=['2023','2024','2025','All (company equal)'],xlabel='Evidence_param - Fixed | joint IBS (negative is better)');ax.invert_yaxis();ax.grid(axis='x',alpha=.2)
    fig.tight_layout();fig.savefig(out/'figures/primary_difference.png',dpi=170);fig.savefig(out/'figures/primary_difference.svg');plt.close(fig)
    def table(df):return df.to_html(index=False,border=0,float_format=lambda v:f'{v:.3g}' if 0<abs(v)<1e-5 else f'{v:.6f}',na_rep='—',escape=True)
    def picture(name):return '<img src="data:image/png;base64,'+base64.b64encode((out/f'figures/{name}.png').read_bytes()).decode()+'">'
    primary=[]
    for y in order:
        rr=scores[(scores.year==y)&(scores.method=='Evidence_param')].iloc[0];ds=p[(p.year==y)&(p.reference=='Fixed')].set_index('state');jj=ds.loc['joint']
        primary.append({'年度':y,'公司':int(rr.companies),'公司周':int(rr.weeks),'ΔS':ds.loc['S','difference'],'ΔD':ds.loc['D','difference'],'ΔR':ds.loc['R','difference'],'Δ联合':jj.difference,'配对95%区间':f'[{jj.CI_low:.6f}, {jj.CI_high:.6f}]'})
    primary=pd.DataFrame(primary);csv(out/'results/primary_comparison.csv',primary)
    new=scores[scores.method.isin(METHODS)].copy();new=new[['year','companies','weeks','method','S','D','R','joint']]
    new.columns=['年度','公司','公司周','方法','S IBS','退市 IBS','恢复 IBS','联合 IBS']
    background=scores[~scores.method.isin(METHODS)][['year','method','S','D','R','joint']]
    contrasts=p[(p.state=='joint')&p.reference.isin(['Recent','Pooled','Fixed'])][['year','reference','difference','CI_low','CI_high']]
    bands=tb.pivot(index=['year','window','state'],columns='method',values='contribution_to_18m_IBS').reset_index();bands['Evidence_param−Fixed']=bands.Evidence_param-bands.Fixed
    bandtable=bands[bands.state=='joint'][['year','window','Evidence_param−Fixed']]
    cov=coverage[(coverage.months==18)&(coverage.population=='mature')][['year','companies','weeks','fallback_weight','tail_weight']]
    cov=cov.rename(columns={'year':'年度','companies':'公司','weeks':'公司周','fallback_weight':'整叶回退权重','tail_weight':'终点续接权重'})
    ct=ct[['year','mean_tail_time_weight','sampled_same_four_method_time_fraction','mean_max_method_spread']].rename(columns={'year':'年度','mean_tail_time_weight':'窗口平均续接权重','sampled_same_four_method_time_fraction':'四方法相同的采样时点比例','mean_max_method_spread':'平均最大概率差'})
    a=a[['year','rho_old','intervals','mean_a','median_a','p10','p90','fraction_a_below_0_1','fraction_at_rho']].rename(columns={'year':'年度','rho_old':'ρ旧','intervals':'叶区间','mean_a':'a均值','median_a':'a中位数','p10':'P10','p90':'P90','fraction_a_below_0_1':'a<0.1比例','fraction_at_rho':'a=ρ比例'})
    integ=max(json.loads(p.read_text()).get('max_IBS_difference',0.) for p in (out/'audit').glob('score_20*.json'))
    baseerr=json.loads((out/'audit/score_summary_checks.json').read_text())['baseline_score_max_error']
    body=f'''<h1>FD-RSF 参数证据：固定森林完整预测比较</h1>
<p class="sub">2026-12-02 · 固定 9 个森林、36 套叶重估版本 · 回顾性方法比较</p>
<div class="lead"><strong>判断：收益只出现在特定年份或结局，需要收窄主张。</strong><p>相对固定旧源折权 Fixed，参数证据在 2023、2024 年的联合 IBS 分别下降 0.001956、0.009314，在 2025 年上升 0.007966。三年公司等权汇总只下降 0.000567，描述性配对 95% 区间为 [−0.005193, 0.003957]。当前没有显示稳定优于简单对照的整体优势。</p><p>2023、2024 年的收益主要在退市误差，恢复误差均略增；2025 年退市与未发生首事件误差均变差。相对 Recent，2023、2024 年联合误差反而更高；2025 年更低。不能据此宣称普遍提高预测精度。</p></div>
<h2>主比较：Evidence_param − Fixed</h2><p>共同主窗口为每条 landmark 后 18 个自然月。负值表示误差下降。公司内先平均合格周，再公司等权；以下 4,513 个成熟公司周属于 133 家公司，并非独立的 4,513 个样本。</p>{table(primary)}
{picture('primary_difference')}
<h2>四方法完整主表</h2><p>联合 IBS = S IBS + D IBS + R IBS，不除以 3。Recent 的准确含义是“近期估计＋共同参考续接”。</p>{table(new)}
<h2>与两个简单对照的比较</h2>{table(contrasts)}
<p>2023、2024 年相对 Fixed 的改善超出固定减少旧资料权重本身的效果，但仍未胜过 Recent。2025 年 Fixed/Pooled 优于 Evidence_param，表明按相容度减少借用并非总有益。三年合并相对 Recent 的联合差只有 −0.000098，相对 Pooled 为 −0.001038，两者配对区间均跨零。相对 Recent 的合并退市 IBS 反而上升 0.004932。</p>
<h2>收益出现在哪个时间段</h2><p>下表全部固定在该年度同一批 18 个月成熟公司周上。每段平方误差积分除以该条记录的完整 18 个月时长，再作公司等权；三段贡献之和精确等于主窗口差值。不能把不同成熟样本的单独 6/12/18 月指标直接当作这项分解。</p>{table(bandtable)}
<p>2023 年改善主要来自 12–18 月；2024 年早期时段变差，12–18 月的改善抵消了早期损失。2025 年三个时段的综合贡献需按上表读出，整体仍比 Fixed 差。时间段描述不构成新的调参或选择窗口。</p>
<h2>退市与恢复：预测和观察曲线</h2><p>图中每年固定使用其 18 个月成熟样本，按公司内周平均、公司间等权计算。横轴是每条记录自身 18 个自然月总时长的比例，并非把 540 天当作 18 个月。6、12、24 个自然月的准确终点 Brier、平均概率、观察比例与 O/E 见 all_scores.csv 和 calibration.csv。2025 年没有成熟 24 个月样本，对应结果留空。</p>{picture('predicted_observed')}
<h2>共同参考实际覆盖多少预测</h2>{table(cov)}{table(ct)}
<p>18 月终点的整叶回退树权重约为 0.14%、0.51%、1.26%；另有 9.37%、9.30%、21.76% 的树权重已进入参考续接。整个窗口的时间覆盖见上表，不能把终点覆盖当成全窗口覆盖。续接只共用原 B-grid 的条件增量；由于各方法在 τ 的状态不同，进入续接不意味着四条曲线相同。相同预测比例另按预定 72 个窗口内中点描述，不作为积分评分或模型选择依据。</p>
<h2>相容度诱导的旧源有效系数 a</h2>{table(a)}
<p>分布按两源暴露均正的叶区间等权汇总，未把它当作企业总体分布。a 的中位数等于各年冻结 rho；低于 0.1 的比例在 2025 年更高。a 是同一段退市、恢复共用的相容度系数，不是新增调优参数，也不等于来源正确概率。零事件仍可支持正风险率，但最大相容点可以位于零风险边界。</p>
<h2>原冻结基准背景</h2>{table(background)}
<p>这些基准与四种新方法使用同一评价周、标签和评分权重。但原叶 AJ 保留训练公司多周及 bootstrap/记录权重；本轮每叶每公司只取首次合格 landmark 并赋权 1，同时改为分段指数风险率。因此相对 B-grid、B-native 或原 V1 Evidence 的全部变化不能归因于证据规则。尤其 2025 年所有新方法改善而 2023/2024 年恶化的现象，不能用来证明相容度借用的优势。</p>
<h2>冻结规则、连续求解与核验</h2>
<p>来源按首次入组年划分：2023 旧源2012–2019/近期2020–2022；2024 旧源2012–2020/近期2021–2023；2025 旧源2012–2021/近期2022–2024。各年标签只使用部署日前资料。训练随访保持完整；共同近期支持端点 τ 后按同叶 B-grid 条件增量续接。近期整叶为空或 S_B(τ)=0 时四方法整叶回退；实测回退均来自近期空叶。</p>
<p>连续读出使用 H(a) 的一维变分目标，清除正分母后枚举至多四次的 H″ 多项式实根，把 H′ 分为单调区间，比较全部数值驻点与端点。另用固定线性/对数密网格核对，并验证目标不低于 Recent、Pooled、Fixed 的参数点。不是一次局部优化或固定点迭代。未重建二维焦元、冲突 K、Bel/Pl，也未拟合 rho。初次 Library ZIP 下载入口不可用时，按其可读复核推导实现等价连续求解；随后收到用户补充的原始 ZIP，已检查内容并将原 continuous_readout.py 原样作为独立核对实现。全部 62,615 个有效叶区间与原实现逐段核对，误差见 original_solver_crosscheck.csv；原两叶 120 个区间也已复算，H 叶关键区间 λ_D≈0.03683829、a≈0.00130016 与原报告一致。</p>
<p>原生积分在 30 日边界、叶支持末端、参考跳点、评价结局和自然月终点处分段，用 8 点 Gauss–Legendre 积分；预定 16 点复核的最大单状态 IBS 差为 {integ:.3g}。原基准评分最大复现误差 {baseerr:.3g}。没有其他失访删失进入成熟评分集合，因此不另造 IPCW 权重。</p>
<p>原评分 draw 表未保存；按冻结种子 20261202 作 1,000 次公司级整轨迹重采样，同一次成员表供全部方法使用。跨年主汇总按 133 家合格公司等权。区间描述固定模型下的配对评分波动，未包含训练结构或可靠性选择的不确定性；这些年度已被查看，仍属回顾性比较。</p>
{table(checks[['year','method','reconstruction_error','reload_error','max_sum_error','min_probability','q_max']])}
<p>精确 q≤2 分解沿用原程序与原乘积参考 Q；最大重构误差 {checks.reconstruction_error.max():.3g}，保存后重载误差为 0。概率与单调性按 10⁻¹² 浮点容差通过。原 B-grid 的末端含约 10⁻¹⁵ 的舍入尾差，条件续接后最低数值为 {checks.min_probability.min():.3g}；保留这一数值记录，没有人为概率地板。外层固定 1/3×1/32；没有按公司删除树或重新归一化。</p>
<h2>交付与复跑范围</h2><p>完整缓存、36 个成员版本、8,812 公司周的四套曲线采样、连续预测函数、固定路由、逐周评分、公司级重采样成员及首次 landmark 明细保留于 Oliver 的本项目 private；Lemon 保存同一任务的授权计算副本。公开包包含配置、全部实现、无企业标识的叶充分统计与参数缓存、汇总评分、配对重采样汇总、图和核验记录。</p>
<pre>python run_comparison.py --mode light --output replay_light
python run_comparison.py --mode full --v1-root /path/to/fdrsf_reliability_rho_v1_20261202 --output new_full_run --workers 3</pre>
<p>轻量入口重算全部叶参数/CIF及配对区间；因不含公司明细与路由，不能独立重建风险集或重新评分企业。完整入口使用私有输入重走公司选取、叶重估、原生评分和结构核验。所有输出目录必须为空，避免覆盖旧结果。Slurm 脚本限定 Lemon 节点；没有新增森林训练，也没有重跑旧支持诊断。</p>
<p class="end"><strong>最终判断：</strong>2023/2024 的退市方向有局部改善证据，2025 的反向结果及与 Recent 的比较限制了主张。当前不支持“参数证据整体优于简单对照”；本固定版本到此结束，不追加 rho、来源窗口或模型搜索。</p>'''
    doc='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FD-RSF 固定森林完整预测比较</title><style>body{max-width:1180px;margin:38px auto;padding:0 24px;font:16px/1.75 system-ui,"Noto Sans CJK SC","Microsoft YaHei",sans-serif;color:#17304a;background:#fff}h1{font-size:30px}h2{margin-top:38px;font-size:22px;border-bottom:2px solid #dce7ef;padding-bottom:8px}.sub{color:#62758a}.lead{background:#f0f5f9;border-left:5px solid #ae3560;padding:20px}table{border-collapse:collapse;width:100%;font-size:13px;margin:18px 0}th,td{padding:7px 8px;text-align:right;border-bottom:1px solid #dce7ef}th{background:#eef3f7}th:first-child,td:first-child{text-align:left}img{max-width:100%;display:block;margin:22px auto}pre{background:#edf2f6;padding:16px;white-space:pre-wrap;font-size:13px}.end{background:#f0f5f9;padding:18px}@media print{body{font-size:10pt}h2{break-after:avoid}table{font-size:8pt}img{max-height:23cm;object-fit:contain}}</style>'+body+'</html>'
    (out/'deliverables/FD_RSF_固定森林完整预测比较_中文报告.html').write_text(doc)
    print('REPORT written',flush=True)

if __name__=='__main__':run(sys.argv[1])
