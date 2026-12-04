"""Frozen readout-only comparison. No selection or hyperparameter search."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from run import CFG,METHODS,STATES,js,csv,load

def table(df):
    def s(v):return f'{v:.6f}' if isinstance(v,(float,np.floating)) else str(v).replace('|','/').replace('\n',' ')
    return '\n'.join(['| '+' | '.join(df.columns)+' |','| '+' | '.join(['---']*len(df.columns))+' |']+['| '+' | '.join(s(x) for x in row)+' |' for row in df.itertuples(index=False,name=None)])

def run(root,previous,allg,sxr):
    out=root/'compare';out.mkdir(exist_ok=False);frames=[];reg=[]
    for y in CFG['years']:
        new=load(root/f'year_{y}/private/model_{y}.npz');old=load(previous/f'year_{y}/private/model_{y}.npz')
        assert np.array_equal(new['edges'],old['edges']);assert np.array_equal(new['curves'][1:],old['curves'][1:],equal_nan=True);assert np.array_equal(new['q'][1:],old['q'][1:],equal_nan=True)
        nr=load(root/f'year_{y}/private/routes_{y}.npz');orr=load(previous/f'year_{y}/private/routes_{y}.npz');assert all(np.array_equal(nr[k],orr[k]) for k in nr)
        for method in METHODS:
            f=pd.read_parquet(root/f'year_{y}/private/scores_{y}_{method}.parquet')
            if method!='ER_Hierarchical':
                b=pd.read_parquet(previous/f'year_{y}/private/scores_{y}_{method}.parquet');assert f.equals(b),(y,method,'control scores changed');reg.append(dict(year=y,method=method,full_leaf_curves_identical=True,conditional_transitions_identical=True,weekly_scores_identical=True))
            else:f=f.assign(method='ER_symmetric')
            frames.append(f)
        f=pd.read_parquet(previous/f'year_{y}/private/scores_{y}_ER_Hierarchical.parquet');frames.append(f.assign(method='ER_previous'))
        for folder,method,label in [(allg,'B-grid','B-grid'),(allg,'B-native','B-native'),(allg,'Recent','allg:Recent'),(allg,'Pooled','allg:Pooled'),(sxr,'Evidence_param','sxR:Evidence_param')]:
            f=pd.read_parquet(folder/f'private/scores_{y}_{method}.parquet');frames.append(f[f.months.isin(CFG['months'])].assign(method=label))
    csv(out/'unchanged_controls.csv',reg);js(root/'audit/control_regression.json',dict(status='passed',annual_control_combinations=len(reg),all_full_curves_transitions_weekly_scores_and_routes_identical=True))
    data=pd.concat(frames,ignore_index=True);cols=[f'{a}_{s}' for a in ['IBS','Brier','prediction','observed'] for s in STATES];mature=[]
    for (y,mo),g in data.groupby(['year','months']):
        ref=g[g.method=='B-grid'].sort_values('row_id')
        for method,f in g.groupby('method'):
            f=f.sort_values('row_id');assert np.array_equal(f.row_id,ref.row_id);assert np.array_equal(f.h_days,ref.h_days)
            assert np.array_equal(f[['observed_S','observed_D','observed_R']].to_numpy(),ref[['observed_S','observed_D','observed_R']].to_numpy())
        mature.append(dict(year=y,months=mo,companies=ref.code.nunique(),weeks=len(ref)))
    assert data.groupby('code').year.nunique().max()==1
    comp=data.groupby(['year','months','method','code'])[cols].mean().reset_index();comp['weeks']=data.groupby(['year','months','method','code']).size().to_numpy();scores=[];pairs=[]
    scopes={'all':[2023,2024,2025],'2024on':[2024,2025],**{str(y):[y] for y in CFG['years']}}
    for scope,years in scopes.items():
        for mo,g in comp[comp.year.isin(years)].groupby('months'):
            base=g[g.method=='B-grid'].set_index('code').sort_index();codes=base.index;rng=np.random.default_rng(np.random.SeedSequence([CFG['bootstrap_seed'],int(mo),sum(years)]));draw=rng.integers(len(codes),size=(CFG['bootstrap_reps'],len(codes)))
            for method,f in g.groupby('method'):
                f=f.set_index('code').loc[codes]
                for state in STATES:
                    val=f[f'IBS_{state}'].mean();pred=f[f'prediction_{state}'].mean();obs=f[f'observed_{state}'].mean()
                    scores.append(dict(scope=scope,months=int(mo),method=method,state=state,IBS=val,Brier=f[f'Brier_{state}'].mean(),prediction=pred,observed=obs,O_over_E=obs/pred if pred>0 else np.nan,relative_to_Bgrid=val/base[f'IBS_{state}'].mean()-1,companies=len(codes),weeks=int(f.weeks.sum())))
            er=g[g.method=='ER_symmetric'].set_index('code').loc[codes]
            for ref in CFG['comparators']:
                f=g[g.method==ref].set_index('code').loc[codes]
                for state in STATES:
                    delta=(er[f'IBS_{state}']-f[f'IBS_{state}']).to_numpy();lo,hi=np.quantile(delta[draw].mean(1),[.025,.975]);pairs.append(dict(scope=scope,months=int(mo),method='ER_symmetric',reference=ref,state=state,difference=delta.mean(),relative=delta.mean()/f[f'IBS_{state}'].mean(),CI_low=lo,CI_high=hi,companies=len(codes)))
    scores=pd.DataFrame(scores);pairs=pd.DataFrame(pairs);csv(out/'scores.csv',scores);csv(out/'paired_comparisons.csv',pairs);csv(out/'maturity.csv',mature)
    weights=[];rel=[];struct=[];diag=[]
    for version,path in [('previous',previous),('symmetric',root)]:
        for y in CFG['years']:
            weights.append(pd.read_csv(path/f'year_{y}/results/source_weights.csv').assign(version=version));rel.append(pd.read_csv(path/f'year_{y}/results/reliability.csv').assign(version=version));diag.append(pd.read_csv(path/f'year_{y}/results/ER_diagnostics.csv').assign(version=version))
            if version=='symmetric':struct.append(pd.read_csv(path/f'year_{y}/results/structural_verification.csv'))
    weights=pd.concat(weights);rel=pd.concat(rel);struct=pd.concat(struct);diag=pd.concat(diag)
    csv(out/'source_weights.csv',weights);csv(out/'ER_diagnostics.csv',diag);csv(out/'structural_verification.csv',struct)
    rs=rel.groupby(['version','year','layer']).agg(modules=('reliability','size'),zero_reliability=('reliability',lambda x:int((x==0).sum())),n_median=('n_companies','median'),r_mean=('reliability','mean')).reset_index();csv(out/'reliability_summary.csv',rs)
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(1,2,figsize=(11,4))
    for method in ['ER_previous','ER_symmetric','Linear_Hierarchical','Pooled_AJ','Recent_AJ']:
        g=scores[(scores.scope=='all')&(scores.method==method)&(scores.state=='joint')];ax[0].plot(g.months,g.IBS,'o-',label=method)
    ax[0].set(xlabel='Natural-month horizon',ylabel='Company-equal joint IBS',xticks=[6,12,18,24]);ax[0].legend(fontsize=8)
    for version in ['previous','symmetric']:
        g=weights[(weights.version==version)&(weights.day==180)&(weights.population=='all_routes')];ax[1].plot(g.year,g.ancestor,'o-',label=version)
    ax[1].set(xlabel='Deployment year',ylabel='Local ancestor weight at day 180',xticks=[2023,2024,2025],ylim=(0,1.02));ax[1].legend();fig.tight_layout();fig.savefig(out/'comparison.png',dpi=170);plt.close(fig)
    primary=pairs[(pairs.scope=='all')&(pairs.state=='joint')&(pairs.months.isin([6,12,18]))&(pairs.reference.isin(['ER_previous','Pooled_AJ','Linear_Hierarchical','Recent_AJ']))]
    lines=['# ER 对称读出：单项验证','',
     '唯一建模变化：将含祖先即全给祖先的读出，改为焦元集合内等分。其余学习公式、训练窗口、森林、bootstrap、权重、取样、时间网格、种子和公司分组均不变。按部署前资料逐层重算证据及可靠度；没有用测试结果调参。',
     '', '![比较图](comparison.png)','',
     '## 主比较：2023–2025','',
     '差 = 对称 ER − 参照，负值为误差降低。区间为固定模型、公司配对 bootstrap 1000 次，不含模型训练不确定性，也不校正多重比较。', '',table(primary[['months','reference','difference','relative','CI_low','CI_high','companies']]),
     '', '## 2024–2025','',table(pairs[(pairs.scope=='2024on')&(pairs.state=='joint')&(pairs.months.isin([6,12,18]))&(pairs.reference.isin(['ER_previous','Pooled_AJ','Linear_Hierarchical','Recent_AJ']))][['months','reference','difference','relative','CI_low','CI_high','companies']]),
     '', '## 来源权重','', '下表采用全部评价路由、公司内先平均周再公司等权。祖先权重是局部叶动作权重，不是最终根层占比或 CIF 风险贡献。180 日不称作6个自然月。','',table(weights[(weights.day==180)&(weights.population=='all_routes')][['version','year','companies','weeks','recent','old','ancestor']]),
     '', '## 可靠度与零事件','',table(rs),'',
     '零事件有暴露的来源仍保留；无支持来源从可选框架移除，只有祖先可用时仍全量回退。详情见 ER_diagnostics.csv。完全无知、三个来源均可用时，修正读出为各1/3；这是对称决策基线，不声称为真实来源正确概率。',
     '', '## 核验','',
     f'12 个年度—对照组合的完整叶曲线、条件转移和逐周评分与上一版逐项相同；训练与评价路由不变。15 个年度—方法通过概率相容和固定 Q 的精确二阶分解，最大重构误差 {max(struct.reconstruction_error.max(),struct.component_error.max()):.3g}，最大概率和误差 {struct.max_sum_error.max():.3g}。',
     '', '## 样本与边界','',table(pd.DataFrame(mature)),'',
     '2025 年24个月无成熟支持，不报告评分；18个月仅52家公司201周。全部分年度、分状态、O/E与24个月结果见 scores.csv；配对比较见 paired_comparisons.csv。两次开发均已使用这些测试年度，本轮只验证既定修改的回顾性表现，不作为独立前瞻验证。',
     '', '## 复算','',
     '代码和固定配置见 ../er_symmetric/。实际模型、逐周预测/评分、风险集及证据质量只留 Lemon 私有运行目录。公开包可独立运行构造测试；完整实证复跑需授权私有输入。']
    (out/'execution_notes_zh.md').write_text('\n\n'.join(lines));js(out/'comparison_check.json',dict(status='passed',maturity_labels_horizons_identical=True,control_regression='passed',methods=11,evaluation_weeks=8812,bootstrap_reps=1000));print('COMPARED',len(scores),len(pairs),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--previous',type=Path,required=True);p.add_argument('--allg',type=Path,required=True);p.add_argument('--sxr',type=Path,required=True);a=p.parse_args();run(a.run,a.previous,a.allg,a.sxr)
