"""Pre-specified aggregate comparisons, not an additional model-selection step."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from run import CFG,STATES,js,csv


def table(df):
    def fmt(v):
        if isinstance(v,(float,np.floating)):return f'{v:.6f}' if np.isfinite(v) else 'NA'
        return str(v).replace('|','/').replace('\n',' ')
    return '\n'.join(['| '+' | '.join(df.columns)+' |','| '+' | '.join(['---']*len(df.columns))+' |']+['| '+' | '.join(fmt(x) for x in row)+' |' for row in df.itertuples(index=False,name=None)])


def run(root):
    out=root/'compare';out.mkdir(exist_ok=False)
    frames=[];tuning=[];cert=[];split=[];coverage=[];struct=[];objectives=[];independent=[];training=[]
    for y in CFG['years']:
        p=root/f'year_{y}'
        for name in ['full_entrypoint','verification','training','split','tuning','certification','score_check']:
            assert json.loads((p/f'audit/{name}.json').read_text())['status']=='passed'
        t=json.loads((p/'audit/tuning.json').read_text());c=json.loads((p/'audit/certification.json').read_text());tuning.append(t);cert.append(c)
        split.append(pd.read_csv(p/'results/split_summary.csv'));coverage.append(pd.read_csv(p/'results/maturity.csv'))
        training.append(pd.read_csv(p/'results/training.csv'));struct.append(pd.read_csv(p/'results/structural_verification.csv'))
        objectives.append(pd.read_csv(p/'results/supported_curve_objectives.csv'))
        f=pd.read_parquet(p/'private/certify_company_coefficients.parquet');draw=np.random.default_rng(np.random.SeedSequence([CFG['bootstrap_seed'],y,991])).integers(len(f),size=(CFG['bootstrap_reps'],len(f)))
        for method,delta in [('ER_symmetric',f.ER_delta),('Tuned_mix',f.tuned_delta),('Guarded_mix',f.tuned_delta if c['gamma_deployed']>0 else f.tuned_delta*0)]:
            lo,hi=np.quantile(delta.to_numpy()[draw].mean(1),[.025,.975]);independent.append(dict(year=y,method=method,reference='Pooled_AJ',difference=delta.mean(),relative=delta.mean()/f.L0.mean(),CI_low=lo,CI_high=hi,companies=len(f),scope='certification_supported_curves_descriptive'))
        for method in CFG['methods']:
            frames.append(pd.read_parquet(p/f'private/scores_{y}_{method}.parquet'))
    data=pd.concat(frames,ignore_index=True);assert data.groupby('code').year.nunique().max()==1
    for (y,m),g in data.groupby(['year','months']):
        baseline=g[g.method.eq('Pooled_AJ')].sort_values('row_id')
        for method,f in g.groupby('method'):
            f=f.sort_values('row_id');assert np.array_equal(f.row_id,baseline.row_id) and np.array_equal(f.h_days,baseline.h_days)
            assert np.array_equal(f[['observed_S','observed_D','observed_R']],baseline[['observed_S','observed_D','observed_R']])
    cols=[f'{metric}_{state}' for metric in ['IBS','Brier','prediction','observed'] for state in STATES]
    comp=data.groupby(['year','months','method','code'])[cols].mean().reset_index()
    comp['weeks']=data.groupby(['year','months','method','code']).size().to_numpy()
    scopes={'all':[2023,2024,2025],'2024on':[2024,2025],**{str(y):[y] for y in CFG['years']}}
    scores=[];pairs=[]
    for scope,years in scopes.items():
        for mo,g in comp[comp.year.isin(years)].groupby('months'):
            base=g[g.method.eq('Pooled_AJ')].set_index('code').sort_index();codes=base.index
            draw=np.random.default_rng(np.random.SeedSequence([CFG['bootstrap_seed'],int(mo),sum(years)])).integers(len(codes),size=(CFG['bootstrap_reps'],len(codes)))
            for method,f in g.groupby('method'):
                f=f.set_index('code').loc[codes]
                for state in STATES:
                    val=f[f'IBS_{state}'].mean();pred=f[f'prediction_{state}'].mean();obs=f[f'observed_{state}'].mean()
                    scores.append(dict(scope=scope,months=int(mo),method=method,state=state,IBS=val,Brier=f[f'Brier_{state}'].mean(),prediction=pred,observed=obs,O_over_E=obs/pred if pred>0 else np.nan,companies=len(codes),weeks=int(f.weeks.sum())))
                    if method!='Pooled_AJ':
                        delta=(f[f'IBS_{state}']-base[f'IBS_{state}']).to_numpy();lo,hi=np.quantile(delta[draw].mean(1),[.025,.975]);pairs.append(dict(scope=scope,months=int(mo),method=method,reference='Pooled_AJ',state=state,difference=delta.mean(),relative=delta.mean()/base[f'IBS_{state}'].mean(),CI_low=lo,CI_high=hi,companies=len(codes)))
    scores=pd.DataFrame(scores);pairs=pd.DataFrame(pairs);tuning=pd.DataFrame(tuning);cert=pd.DataFrame(cert)
    for name,obj in [('scores',scores),('paired_comparisons',pairs),('tuning',tuning),('certification',cert),('independent_validation',independent),('split_summary',pd.concat(split)),('maturity',pd.concat(coverage)),('structural_verification',pd.concat(struct)),('supported_curve_objectives',pd.concat(objectives)),('training',pd.concat(training))]:csv(out/f'{name}.csv',obj)
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(1,2,figsize=(11,4))
    for method in CFG['methods']:
        f=scores[(scores.scope=='all')&(scores.state=='joint')&(scores.method==method)];ax[0].plot(f.months,f.IBS,'o-',label=method)
    ax[0].set(xlabel='Natural-month horizon',ylabel='Company-equal joint IBS',xticks=CFG['months']);ax[0].legend(fontsize=8)
    ax[1].bar(tuning.year-.15,tuning.gamma_tuned,width=.3,label='Tuned gamma');ax[1].bar(cert.year+.15,cert.gamma_deployed,width=.3,label='Guarded gamma')
    ax[1].set(xlabel='Deployment year',ylabel='ER curve weight',xticks=CFG['years'],ylim=(0,1.03));ax[1].legend();fig.tight_layout();fig.savefig(out/'comparison.png',dpi=170);plt.close(fig)
    main=pairs[(pairs.scope=='all')&(pairs.state=='joint')&(pairs.months.isin([6,12,18]))]
    joint=scores[(scores.scope=='all')&(scores.state=='joint')&(scores.months.isin([6,12,18]))]
    byyear=pairs[(pairs.scope.isin(['2023','2024','2025']))&(pairs.state=='joint')]
    result='三年独立验收均保留 Pooled。' if (cert.gamma_deployed==0).all() else '部分年度的独立验收采用了混合预测，年度决定见下表。'
    lines=['# FD-RSF：独立重训与基准保护混合实验','',
        f'完成 2023–2025 年 9 个成员森林（288 棵树）的重新训练。每个年度只学习一个完整曲线混合系数 γ。{result} 本轮同时保留未经验收保护的 Tuned_mix，避免把退回基准描述成 ER 已取得收益。','',
        '![比较图](comparison.png)','',
        '## 样本隔离与冻结规则','',
        '近期公司按固定公司散列分为约60%建模、20%调权重、20%验收；旧源公司全部用于建模。所有周记录随公司分组。切点、分裂、公司bootstrap、AJ、ER证据及可靠度、解释用乘积Q均仅使用建模公司；原79输入变量、q≤2、深度4、每成员32树及种子17/43/101不变。外层保持成员等权、成员内树等权。没有在验收后把留出公司加回重训。','',
        table(pd.concat(split)), '',
        '独立性指本轮算法的样本隔离；金融企业之间的统计独立和验证/部署同分布仍是风险定理的假设，并非由散列分组证实。此前已查看这些历史年度，重新划分不能抹除开发历史，本轮是回顾性验证，不称独立前瞻发现。','',
        '## 校准目标与解析最优读出','',
        'Pγ=(1−γ)Pooled+γ ER，在叶内混合完整S/D/R曲线。γ不随公司、叶、时间或原因改变。目标是近期公司在部署前截止及训练模型共同支持范围内的完整可观察曲线：每条周记录的精确时间积分除以其可评分宽度，公司内平均所有周后公司等权。没有统一截在12个月，也不把这个变长目标称为完整18个月总体IBS。','',
        'L(γ)=L(0)+2Bγ+Aγ²，A≥0；γ=clip(−B/A,0,1)，A=0时取0。该目标上的校准不劣保证逐年核验；未使用部署年测试结局选γ。','',
        table(tuning[['year','companies','weeks','gamma_tuned','baseline_objective','tuned_objective','improvement','direct_quadratic_error']]),'',
        '## 独立验收及其边界','',
        '验收公司未参与前述任何拟合。定义公司损失差Z=(IBS_mix−IBS_Pooled)/2，Z∈[−1,1]。固定候选的单侧Hoeffding上界为mean(Z)+sqrt(2 log(1/α)/n)，每年α=0.05/3。只有上界≤0才采用选出的γ，否则令部署γ=0。γ本来为0时用函数恒等性直接确认退回基准。三年度用并集界；无需假设年度验收彼此独立。','',
        table(cert[['year','n_companies','gamma_tuned','mean_difference_normalized','radius_normalized','upper_bound_normalized','gamma_deployed','reason']]),'',
        '此概率保证只针对所定义的同分布、公司独立、可观察曲线总体的期望风险，不保证每次测试成绩或制度改变后的未来风险。普通公司bootstrap区间仅作描述，没有替代该有限样本上界。小样本下上界可能保守；本轮不更换阈值或界。','',
        table(pd.DataFrame(independent)[['year','method','difference','relative','CI_low','CI_high','companies']]),'',
        '## 部署年度的回顾性预测比较','',
        '四方法使用同一批重新训练的树、相同路由和支持。差=该方法−重新训练的Pooled，负值更好。区间为固定模型的1000次公司配对bootstrap，不含重训不确定性，不校正这里的多项描述比较。该结果不与原全样本森林混为同一基准。','',
        table(joint[['months','method','IBS','companies','weeks']]),'',
        table(main[['months','method','difference','relative','CI_low','CI_high','companies']]),'',
        '## 2024–2025与分年度附表','',
        table(pairs[(pairs.scope=='2024on')&(pairs.state=='joint')&(pairs.months.isin([6,12,18]))][['months','method','difference','relative','CI_low','CI_high','companies']]),'',
        table(byyear[['scope','months','method','difference','relative','CI_low','CI_high','companies']]),'',
        '## 支持与核验','',table(pd.concat(coverage)),'',
        '自然月期限按每条landmark的实际日历天数计算；2025年24个月无成熟支持，18个月的有限成熟周数单列。完整D/R/S评分、Brier及O/E见scores.csv。任何超出共同支持的期限均显式报告未支持，不以常数或零值外推。','',
        table(pd.concat(struct)[['year','method','common_support_days','max_path_variables','max_probability_sum_error','reconstruction_error','component_error']]),'',
        '独立审计另行核对：原训练资料的精确子集、保留公司排除、训练切点与bootstrap、分段积分、γ解析解、验收决定、评价加载顺序、混合恒等式、完整曲线概率约束和原精确二阶程序。','',
        '## 复跑与交付边界','',
        '代码和冻结规则见../er_safe/，一键入口为reproduce.sh；完整实证需要授权的Lemon私有输入。公司角色、成员模型、叶系数、预测、逐周评分均留Lemon的private目录。公开包只含代码、汇总、日志和核验；可独立复跑构造自检，不能由公开汇总重建私有风险集。']
    (out/'execution_notes_zh.md').write_text('\n\n'.join(lines))
    js(out/'comparison_check.json',dict(status='passed',methods=4,annual_forests_retrained=9,matching_rows_and_maturity=True,
        calibration_rule_unchanged=True,all_guarded_equal_baseline=bool((cert.gamma_deployed==0).all()),evaluation_weeks=int(data.drop_duplicates(['year','row_id']).shape[0])))
    print('COMPARE COMPLETE',len(scores),len(pairs),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();run(a.run)
