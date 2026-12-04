"""Prespecified descriptive comparison; reads private scores, emits aggregates."""
import argparse,sys,json
from pathlib import Path
import numpy as np
import pandas as pd
from run import CFG,METHODS,STATES,js,csv,load

def mdtable(df):
    def cell(v):
        if isinstance(v,(float,np.floating)):return f'{v:.6f}'
        return str(v).replace('|','\\|').replace('\n',' ')
    lines=['| '+' | '.join(map(str,df.columns))+' |','| '+' | '.join(['---']*len(df.columns))+' |']
    lines+=['| '+' | '.join(cell(x) for x in row)+' |' for row in df.itertuples(index=False,name=None)]
    return '\n'.join(lines)

def run(root,allg,sxr,output=None):
    out=output or root/'compare';out.mkdir(exist_ok=False);frames=[]
    for y in CFG['years']:
        for method in METHODS:
            d=pd.read_parquet(root/f'year_{y}/private/scores_{y}_{method}.parquet');frames.append(d)
        for folder,method,label in [(allg,'B-grid','B-grid'),(allg,'B-native','B-native'),(allg,'Recent','allg:Recent'),(allg,'Pooled','allg:Pooled'),(sxr,'Evidence_param','sxR:Evidence_param')]:
            d=pd.read_parquet(folder/f'private/scores_{y}_{method}.parquet');d=d[d.months.isin(CFG['months'])].copy();d['method']=label;frames.append(d)
    data=pd.concat(frames,ignore_index=True);measures=[f'{a}_{s}' for a in ['IBS','Brier','prediction','observed'] for s in STATES]
    checks=[]
    for (y,m),g in data.groupby(['year','months']):
        ref=g[g.method=='B-grid'].sort_values('row_id')
        for method,f in g.groupby('method'):
            f=f.sort_values('row_id');assert np.array_equal(f.row_id,ref.row_id),(y,m,method,'maturity mismatch')
            assert np.array_equal(f[['observed_S','observed_D','observed_R']].to_numpy(),ref[['observed_S','observed_D','observed_R']].to_numpy())
            assert np.array_equal(f.h_days.to_numpy(),ref.h_days.to_numpy())
        checks.append(dict(year=int(y),months=int(m),weeks=len(ref),companies=ref.code.nunique(),methods=g.method.nunique()))
    # Each evaluation company belongs to exactly one annual cohort.
    assert data.groupby('code').year.nunique().max()==1,'Repeated company across deployment years needs clustered regrouping'
    c=data.groupby(['year','months','method','code'])[measures].mean().reset_index();c['weeks']=data.groupby(['year','months','method','code']).size().to_numpy()
    results=[];pairs=[]
    scopes={'all':[2023,2024,2025],'2024on':[2024,2025],**{str(y):[y] for y in CFG['years']}}
    for scope,years in scopes.items():
        for mo,g in c[c.year.isin(years)].groupby('months'):
            base=g[g.method=='B-grid'].set_index('code').sort_index();codes=base.index
            rng=np.random.default_rng(np.random.SeedSequence([CFG['bootstrap_seed'],int(mo),sum(years)]));draw=rng.integers(len(codes),size=(CFG['bootstrap_reps'],len(codes)))
            for method,f in g.groupby('method'):
                f=f.set_index('code').loc[codes]
                for state in STATES:
                    value=f[f'IBS_{state}'].mean();pred=f[f'prediction_{state}'].mean();obs=f[f'observed_{state}'].mean()
                    results.append(dict(scope=scope,months=int(mo),method=method,state=state,IBS=float(value),Brier=float(f[f'Brier_{state}'].mean()),prediction=float(pred),observed=float(obs),O_over_E=float(obs/pred) if pred>0 else np.nan,companies=len(codes),weeks=int(f.weeks.sum()),relative_to_Bgrid=float(value/base[f'IBS_{state}'].mean()-1)))
            er=g[g.method=='ER_Hierarchical'].set_index('code').loc[codes]
            for ref in CFG['comparators']:
                f=g[g.method==ref].set_index('code').loc[codes]
                for state in STATES:
                    delta=(er[f'IBS_{state}']-f[f'IBS_{state}']).to_numpy();lo,hi=np.quantile(delta[draw].mean(1),[.025,.975])
                    pairs.append(dict(scope=scope,months=int(mo),method='ER_Hierarchical',reference=ref,state=state,difference=float(delta.mean()),relative=float(delta.mean()/f[f'IBS_{state}'].mean()),CI_low=float(lo),CI_high=float(hi),companies=len(codes)))
    scores=pd.DataFrame(results);paired=pd.DataFrame(pairs);csv(out/'scores.csv',scores);csv(out/'paired_comparisons.csv',paired);csv(out/'maturity.csv',checks)
    reliability=pd.concat([pd.read_csv(root/f'year_{y}/results/reliability.csv') for y in CFG['years']],ignore_index=True)
    summary=reliability.groupby(['year','layer']).agg(modules=('reliability','size'),zero_reliability=('reliability',lambda x:int((x==0).sum())),n_min=('n_companies','min'),n_median=('n_companies','median'),n_max=('n_companies','max'),r_mean=('reliability','mean'),r_median=('reliability','median')).reset_index();csv(out/'reliability_summary.csv',summary)
    weights=pd.concat([pd.read_csv(root/f'year_{y}/results/source_weights.csv') for y in CFG['years']]);csv(out/'source_weights.csv',weights)
    diagnostics=pd.concat([pd.read_csv(root/f'year_{y}/results/ER_diagnostics.csv') for y in CFG['years']]);csv(out/'ER_diagnostics.csv',diagnostics)
    verify=pd.concat([pd.read_csv(root/f'year_{y}/results/structural_verification.csv') for y in CFG['years']]);csv(out/'structural_verification.csv',verify)
    # Fixed support bands; every leaf interval is one unit here, not an independent firm.
    support_rows=[]
    for y in CFG['years']:
        s=pd.read_parquet(root/f'year_{y}/private/support_{y}.parquet');d=pd.read_parquet(root/f'year_{y}/private/ER_diagnostics_{y}.parquet')
        s=s[(s.layer=='leaf')&(s.source=='recent')];z=d.merge(s[['seed','tree','node','day','at_risk_companies','D_companies']],on=['seed','tree','node','day'],validate='one_to_one')
        z['band']=pd.cut(z.at_risk_companies,[-1,0,4,9,19,np.inf],labels=['0','1-4','5-9','10-19','20+'])
        for (day,band),g in z.groupby(['day','band'],observed=True):
            eligible=g.recent_zero_D&g.ancestor_positive_D
            support_rows.append(dict(year=y,day=int(day),band=str(band),leaf_intervals=len(g),zero_recent_positive_ancestor=int(eligible.sum()),of_these_positive_ER=int((eligible&g.ER_positive_D).sum()),mean_ancestor_weight=float(g.ancestor_weight.mean())))
    csv(out/'zero_event_support_bands.csv',support_rows)
    # Fixed figures, one curve per method; no plotting of individual companies.
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(1,2,figsize=(11,4))
    for method in METHODS+['B-grid','allg:Recent','sxR:Evidence_param']:
        g=scores[(scores.scope=='all')&(scores.method==method)&(scores.state=='joint')]
        axs[0].plot(g.months,g.IBS,'o-',label=method)
    axs[0].set(xlabel='Natural-month horizon',ylabel='Company-equal joint IBS',xticks=[6,12,18,24]);axs[0].legend(fontsize=7)
    w=weights[(weights.population=='all_routes')&(weights.day==180)].set_index('year')
    bottom=np.zeros(len(w))
    for col in ['recent','old','ancestor']:
        axs[1].bar(w.index.astype(str),w[col],bottom=bottom,label=col);bottom+=w[col]
    axs[1].set(ylabel='Mean local leaf action weight at day 180',ylim=(0,1));axs[1].legend();fig.tight_layout();fig.savefig(out/'comparison.png',dpi=170);plt.close(fig)
    ncompanies=data[data.method=='ER_Hierarchical'].code.nunique();allweeks=sum(json.loads((root/f'year_{y}/audit/fit.json').read_text())['evaluation_rows'] for y in CFG['years'])
    lines=['# 固定森林分层 ER 网络：执行与结果','',
      '本轮采用来源选择框架上的真实 ER 焦元合成，并按已冻结规则读出近期、旧源和祖先权重；未沿用似然门控或旧 rho。所有结果是现有年度的回顾性比较。',
      '',f'固定 3 年 × 3 种子 × 32 棵树；全部路由 {allweeks:,} 公司周。成熟评价按公司内先平均周、公司间等权；不同期限的成熟集合不同。代码、配置与输入在运行前记录哈希。',
      '', '## 方法与边界', '',
      '根层为袋内全历史 AJ，首次引入第二特征前的节点为一阶祖先，终端叶为第三层。近期袋外公司按固定散列划分六个互斥组，分别为祖先和叶的两个证据模块及独立可靠度组。校准不使用测试年度结局。每棵树分裂只用袋内公司；共享切点网格使用训练特征，未声称完全独立外部验证。',
      '重要性 w 固定为各 0.5；可靠度来自独立组的条件 Brier 工作标度。先形成嵌套焦元，再用 eta=w/(1+w−r) 构造带可靠度的质量，真实求交，分别移除冲突及 Phi 剩余。含祖先的焦元回到祖先。单个活动模块时 ER 的最终归一化会抵消 eta；这是该合成规则的性质，不能声称单个模块的 r 继续缩放其最终读出。',
      '各来源 AJ 用原始事件时点风险集，之后映射 30 日边界。相同权重混合 S/D/R 条件转移，再递推 CIF。无支持来源移除；根层无支持尾部留空。新方法均为网格步函数，不含季节或 shift；与旧连续模型的差异含表示、取样和回退机制，不能全归因 ER。',
      '', '## 主比较：2023–2025', '',
      '表中差 = ER − 参照，负值表示 ER 的 IBS 较低。95% 区间是固定模型的公司配对 bootstrap，不包含模型训练或校准不确定性，不进行多重性校正，也不作预设“优越性通过”判断。','',
      mdtable(paired[(paired.scope=='all')&(paired.state=='joint')&(paired.months.isin([6,12,18]))][['months','reference','difference','relative','CI_low','CI_high','companies']]),
      '', '## 2024–2025', '',mdtable(paired[(paired.scope=='2024on')&(paired.state=='joint')&(paired.months.isin([6,12,18]))][['months','reference','difference','relative','CI_low','CI_high','companies']]),
      '', '## 可靠度与回退', '',mdtable(summary),'',
      '上述 n 是可靠度保留组中实际有支持的独立公司数；不是树数、周数或事件重复次数。下表是叶层局部动作权重，祖先权重不等同最终根层占比，更不等同退市 CIF 风险贡献。','',mdtable(weights[weights.day==180]),
      '', '## 零退市与支持', '',
      '近期条件转移为零只是一项候选估计。本构造保留祖先焦元，因此不能逻辑否决祖先的正退市风险。下表按 30 日区间统计叶数，不是独立企业数；完整支持分档见 zero_event_support_bands.csv。双源及祖先都没有观察到风险时，本轮也不强制点预测为正。','',
      mdtable(diagnostics[diagnostics.day.isin([180,360,540])][['year','day','leaves','mean_conflict','mean_ancestor_weight','recent_zero_D','zero_recent_but_positive_ancestor_and_ER']]),
      '', '## 概率与二阶结构', '',
      f'所有 15 个年度—方法组合通过非负、单调、S+D+R=1 检查。原 Q 不变，原路径最多两个变量，外层权重保持 1/96。最大概率和误差 {verify.max_sum_error.max():.3g}；原分解程序最大重构/分量求和误差 {max(verify.reconstruction_error.max(),verify.component_error.max()):.3g}。保存后重载一致。',
      '', '## 成熟样本与附表', '',mdtable(pd.DataFrame(checks)),
      '', '24 个月只在有成熟支持的年度报告；2025 年不填 24 个月。2025 年 18 个月仅使用其成熟短窗口周记录，不能解释为该年完整随访总体的固定 18 个月效能。所有年度、S/D/R、O/E 与 24 个月结果见 scores.csv 和 paired_comparisons.csv。',
      '', '## 复算与限制', '',
      '入口 run.py、run_er.slurm、protocol.json 保留；构造测试与实际年度运行均有日志和核验 JSON。需要 Lemon 私有冻结输入，公开包不能复造风险集。未新增森林训练或超参数搜索。ER 的独立证据假设在此是条件建模约定；互斥公司组不等于已经证明整个森林的统计独立性。Bel/Pl 是来源选择证据，不是事件风险的 95% 区间。公开报告不含企业标识、成员模型、预测或逐周评分。',
      '', '训练窗口、网格、角色划分及可靠度规则均未根据测试结果调整。实验会如实保留回退过多、没有改善或与预期相反的结果。']
    (out/'execution_notes_zh.md').write_text('\n\n'.join(lines),encoding='utf-8')
    js(out/'comparison_check.json',dict(status='passed',mature_sets_identical=True,observed_labels_identical=True,horizon_days_identical=True,companies_unique_across_years=True,annual_method_combinations=15,bootstrap_reps=CFG['bootstrap_reps'],evaluation_weeks=allweeks))
    print('COMPARED',len(scores),len(paired),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--allg',type=Path,required=True);p.add_argument('--sxr',type=Path,required=True);p.add_argument('--output',type=Path);a=p.parse_args();run(a.run,a.allg,a.sxr,a.output)
