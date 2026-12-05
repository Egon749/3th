"""Post-lock verification, retrospective comparisons and aggregate-only reporting."""
from pipeline import *
from compare import table
import subprocess

def audit_oof(root,prev,v):
    records=[]
    for y in CFG['years']:
        out=root/f'year_{y}';source,rows,cap=inputs(v,y);fit=json.loads((out/'audit/fit_locked.json').read_text());w=np.array(fit['weights4']);totals=[];counts=[];maxdirect=0.
        for fold in range(5):
            ctx=prev/f'contexts/{y}_fold{fold}';net=load(ctx/'private/network.npz');rr=local_artifact(ctx/'private/validation_routes.npz');ix=pd.Series(np.arange(len(rows)),index=rows.row_id).loc[rr['row_ids']].to_numpy();h=np.minimum(cap[ix],net['edges'][-1]);mi={m:i for i,m in enumerate(net['methods'])};s=pd.read_parquet(out/f'private/support_{fold}.parquet').s.to_numpy()
            B=np.einsum('c,lchk->lhk',w,net['basis']);base=forest_predict(B,rr['routes']);curves=[B]
            for name,key in [('Constrained_ER_increment','CURVE'),('Constrained_linear_increment','LINEAR')]:
                la=next(z['lambda_'] for z in fit['fits'] if z['branch']==name);T=B+s[:,None,None]*(net['curves'][mi[fit['frozen_selected'][key]]]-B);curves.append(mix(B,T,la))
            vals=[]
            for C in curves:
                P=forest_predict(C,rr['routes']);L=score_curves(P,net['edges'],h,source['time'][ix],source['event'][ix])[0]
                means=average_rows(L,source['groups'][ix]);vals.append(means.mean().to_numpy())
                sample=np.unique(np.linspace(0,len(P)-1,61,dtype=int));direct=direct_loss(P[sample],net['edges'],h[sample],source['time'][ix][sample],source['event'][ix][sample]);err=float(abs(direct-L[sample,:3]).max());maxdirect=max(maxdirect,err);assert err<1e-10
            totals.append(vals);counts.append(len(means))
        actual=np.average(totals,axis=0,weights=counts);qp=json.loads((out/'audit/constrained_fit.json').read_text());expected=[qp['fit']['loss']]+[next(z['fitted_loss'] for z in fit['fits'] if z['branch']==m) for m in METHODS[5:]]
        error=float(abs(actual-np.array(expected)).max());assert error<1e-10
        records.append(dict(year=y,weighted_OOF_loss_error=error,independent_integral_error=maxdirect,OOF_companies=sum(counts)))
    freeze=json.loads((root/'audit/code_before_fit.json').read_text())
    assert all(digest(HERE/f['path'])==f['sha256'] for f in freeze['files'])
    js(root/'audit/independent_audit.json',dict(status='passed',years=records,code_unchanged_during_fit=True,secondary_losses_directly_recomputed=True))

def compare_results(root,prev,v):
    out=root/'compare';out.mkdir(exist_ok=False);allframes=[];evidence=[];accept=[]
    oldnames=['Tuned_ER','Tuned_linear']
    for y in CFG['years']:
        yr=root/f'year_{y}';assert json.loads((yr/'audit/full_entrypoint.json').read_text())['status']=='passed'
        for method in METHODS:allframes.append(pd.read_parquet(yr/f'private/scores_{y}_{method}.parquet'))
        # Frozen historical comparators, read only, on exactly the same score rows.
        base=allframes[-len(METHODS)]
        rows=pd.read_parquet(v/f'baseline/data/{y}_test_rows.parquet',columns=['row_id','code','annual_time','annual_event']);ix=pd.Series(np.arange(len(rows)),index=rows.row_id)
        for oldname in oldnames:
            f=pd.read_parquet(prev/f'year_{y}/private/scores_{y}_{oldname}.parquet');full=base[base.months.eq(0)].copy();pred=local_artifact(prev/f'year_{y}/private/predictions_{y}_{oldname}.npz');ii=ix.loc[full.row_id].to_numpy()
            vals=score_curves(pred['states'][ii],pred['edges'],full.h_days.to_numpy(),rows.annual_time.to_numpy()[ii],rows.annual_event.to_numpy()[ii])
            for metric,z in zip(['IBS','Brier','prediction','observed'],vals):
                for k,s in enumerate(STATES):full[f'{metric}_{s}']=z[:,k]
            f=pd.concat([full,f],ignore_index=True);f['method']='Frozen_'+oldname;allframes.append(f)
    df=pd.concat(allframes,ignore_index=True);assert df.groupby('code').year.nunique().max()==1
    cols=[f'{metric}_{s}' for metric in ['IBS','Brier','prediction','observed'] for s in STATES]
    comp=df.groupby(['year','months','method','code'])[cols].mean().reset_index();comp['weeks']=df.groupby(['year','months','method','code']).size().to_numpy()
    comp.to_parquet(root/'private/company_scores.parquet',index=False)
    pairs=[];scores=[];scopes={'all':[2023,2024,2025],'2024on':[2024,2025],**{str(y):[y] for y in CFG['years']}}
    comparisons=[(m,'Pooled_AJ') for m in METHODS[1:]+['Frozen_Tuned_ER','Frozen_Tuned_linear']]+[(m,'Protected_linear') for m in METHODS[2:4]]+[(METHODS[2],METHODS[3]),(METHODS[5],METHODS[4]),(METHODS[6],METHODS[4]),(METHODS[5],METHODS[6])]
    for scope,years in scopes.items():
        for mo,g in comp[comp.year.isin(years)].groupby('months'):
            base=g[g.method.eq('Pooled_AJ')].set_index('code').sort_index();codes=base.index;by={m:f.set_index('code').loc[codes] for m,f in g.groupby('method')}
            draw=np.random.default_rng(np.random.SeedSequence([CFG['bootstrap_seed'],int(mo),sum(years)])).integers(len(codes),size=(CFG['bootstrap_reps'],len(codes)))
            for m,f in by.items():
                assert np.array_equal(f.weeks,base.weeks)
                for state in STATES:
                    pred=f[f'prediction_{state}'].mean();obs=f[f'observed_{state}'].mean();scores.append(dict(scope=scope,months=mo,method=m,state=state,IBS=f[f'IBS_{state}'].mean(),prediction=pred,observed=obs,O_over_E=obs/pred if pred>0 else np.nan,companies=len(codes),weeks=int(f.weeks.sum())))
            for m,b in comparisons:
                for state in STATES:
                    delta=(by[m][f'IBS_{state}']-by[b][f'IBS_{state}']).to_numpy();lo,hi=np.quantile(delta[draw].mean(1),[.025,.975]);den=by[b][f'IBS_{state}'].mean()
                    if m in METHODS[1:4] and state=='D' and b=='Pooled_AJ':assert np.array_equal(delta,np.zeros_like(delta))
                    pairs.append(dict(scope=scope,months=mo,method=m,reference=b,state=state,difference=delta.mean(),relative=delta.mean()/den if den>0 else np.nan,CI_low=lo,CI_high=hi,companies=len(codes)))
    csv(out/'scores.csv',scores);csv(out/'paired_comparisons.csv',pairs)
    for name in ['tuning','structural_verification','evidence_support','attainable_frontier','maturity','old_acceptance_retrospective']:
        csv(out/f'{name}.csv',pd.concat([pd.read_csv(root/f'year_{y}/results/{name}.csv') for y in CFG['years']]))
    # Descriptive intervals for already-viewed acceptance companies, never re-certification.
    for y in CFG['years']:
        yr=root/f'year_{y}';base=pd.read_parquet(yr/'private/old_acceptance_Pooled_AJ.parquet');codes=base.index
        draw=np.random.default_rng(np.random.SeedSequence([CFG['bootstrap_seed'],y,991])).integers(len(codes),size=(1000,len(codes)))
        for m in METHODS:
            f=pd.read_parquet(yr/f'private/old_acceptance_{m}.parquet').loc[codes]
            for k in STATES:
                d=(f[k]-base[k]).to_numpy();lo,hi=np.quantile(d[draw].mean(1),[.025,.975]);accept.append(dict(year=y,method=m,state=k,difference=d.mean(),CI_low=lo,CI_high=hi,companies=len(codes),retrospective_not_acceptance=True))
    csv(out/'old_acceptance_paired_retrospective.csv',accept)
    js(out/'comparison_check.json',dict(status='passed',rows_matched=True,company_equal_after_week_mean=True,all_weeks=int(df.drop_duplicates(['year','row_id']).shape[0]),months_zero_means_complete_observable_curve=True,bootstrap_reps=1000,descriptive_fixed_model_intervals=True,no_multiple_comparison_adjustment=True))
    return pd.DataFrame(pairs),pd.DataFrame(scores)

def diagnostics(root,prev,v):
    records=[];fractions=[];unit=[];maxerr=0.
    for y in CFG['years']:
        out=root/f'year_{y}';z=load(out/'private/model.npz');curves=z['curves'];edges=z['edges'];sup=pd.read_parquet(out/'private/leaf_support_caps.parquet');routes=load(out/'private/test_routes.npz')['routes'];d=pd.read_parquet(v/f'baseline/data/{y}_test_rows.parquet',columns=['row_id','code','annual_time','annual_event']);scores=pd.read_parquet(out/f'private/scores_{y}_Protected_linear.parquet');idx=pd.Series(np.arange(len(d)),index=d.row_id)
        fit=json.loads((out/'audit/fit_locked.json').read_text());net=load(prev/f'contexts/{y}_full/private/network.npz');mi={m:i for i,m in enumerate(net['methods'])}
        B=curves[1];P0=forest_predict(B,routes);C=curves[2];P1=forest_predict(C,routes)
        target,_=recovery_target(B,net['curves'][mi[fit['frozen_selected']['CURVE']]],sup.s.to_numpy());unitP=forest_predict(target,routes)
        active=sup.active_modules.to_numpy();parts=[forest_predict(B+(C-B)*(active==k)[:,None,None],routes) for k in [0,1,2]]
        for mo in [-1,0,6,12,18,24]:
            f=scores if mo==-1 else scores[scores.months.eq(mo)]
            if mo==-1:ii=np.arange(len(d));codes=d.code.to_numpy()
            else:
                if not len(f):continue
                ii=idx.loc[f.row_id].to_numpy();codes=f.code.to_numpy()
            for k in [0,1,2]:
                raw=(active[routes[ii]]==k);frac=raw.mean(1);company=average_rows(frac,codes)
                fractions.append(dict(year=y,months=mo,active_modules=k,company_equal_route_fraction=float(company[0].mean()),companies=len(company),companies_with_any_path=len(set(codes[raw.any(1)])),weeks=len(ii),paths=int(raw.sum()),total_paths=int(raw.size)))
            if mo==-1:continue
            h=f.h_days.to_numpy();t=d.annual_time.to_numpy()[ii];j=d.annual_event.to_numpy()[ii]
            A,X=terms(P0[ii],P1[ii],edges,h,t,j);UA,UX=terms(P0[ii],unitP[ii],edges,h,t,j)
            for state,k in zip(STATES,range(4)):
                means=average_rows(np.c_[UA[:,k],UX[:,k]/2],codes).mean()
                unit.append(dict(year=y,months=mo,state=state,A=float(means[0]),C=float(means[1]),unit_step_difference=float(means[0]+2*means[1])))
            total=np.zeros_like(A)
            for group,pg in enumerate(parts):
                own,cross=terms(P0[ii],pg[ii],edges,h,t,j);other=P0[ii]+P1[ii]-pg[ii];otherA,_=terms(P0[ii],other,edges,h,t,j)
                allocated=(A+own-otherA)/2;total+=allocated+cross
                for k,state in enumerate(STATES):
                    m=average_rows(np.c_[own[:,k],allocated[:,k],cross[:,k]],codes).mean()
                    records.append(dict(year=y,months=mo,active_modules=group,state=state,own_square=m[0],allocated_square=m[1],cross=m[2],difference_contribution=m[1]+m[2],companies=len(set(codes)),weeks=len(codes)))
            err=float(abs(total-(A+X)).max());maxerr=max(maxerr,err);assert err<1e-10
    csv(root/'compare/route_support.csv',fractions);csv(root/'compare/single_panel_loss_contributions.csv',records);csv(root/'compare/ER_unit_direction_diagnostics.csv',unit)
    js(root/'audit/loss_decomposition_check.json',dict(status='passed',max_identity_error=maxerr,allocation='inner product of each panel-count direction with total direction; cross-products split symmetrically',not_causal_attribution=True,unit_direction_not_used_for_test_selection=True))

def report(root,pairs,scores):
    out=root/'compare';tune=pd.read_csv(out/'tuning.csv');sup=pd.read_csv(out/'evidence_support.csv');struct=pd.read_csv(out/'structural_verification.csv');route=pd.read_csv(out/'route_support.csv');front=pd.read_csv(out/'attainable_frontier.csv')
    def pair_table(scope,mo,method,ref):
        f=pairs[(pairs.scope==scope)&pairs.months.eq(mo)&pairs.method.eq(method)&pairs.reference.eq(ref)]
        return f[['state','difference','relative','CI_low','CI_high','companies']]
    lines=['# FD-RSF：退市保护与 ER 增量回顾性实验','',
      '本轮复用冻结森林与候选曲线，无森林训练，无 r/tau 搜索。普通候选为原先选定的 raw Linear_curve，ER 候选为原先选定的 raw ER_shared_curve；不把原先 Tuned 曲线再次当作原始候选。c=5 在运行前固定。',
      '', '主目标为部署前可观察完整曲线的公司等权联合 IBS，先在公司内平均周记录。主实验用原 tune 公司拟合一个步长，恢复损失要求不劣于前一基线；退市由结构保证逐点相等。所有新评价均为回顾性。months=0 表示截至各周日历可观察末端与共同缓存支持末端的较短者，不是固定期限的无偏 IBS。6/12/18/24 是自然月成熟样本附表。',
      '', '## 1. 三组主实验与匹配对照', '',
      'Pooled_AJ 为基线；Protected_linear 固定退市，仅向普通候选更新恢复；Protected_ER_increment 从该组合向 ER 更新恢复，外乘 n/(n+5)；Protected_linear_increment 使用同一公司数折扣、相同终点上限、相同步长数和调权样本，但方向仍来自普通候选。各叶步长对全部时间固定，零证据叶保持普通组合。',
      '', '全年度完整可观察曲线：', '']
    for method,ref in [(METHODS[1],METHODS[0]),(METHODS[2],METHODS[1]),(METHODS[3],METHODS[1]),(METHODS[2],METHODS[3])]:
        lines += [f'**{method} − {ref}**', '',table(pair_table('all',0,method,ref)),'']
    lines+=['18 个月（全年度；仅成熟公司周）：','']
    for method,ref in [(METHODS[1],METHODS[0]),(METHODS[2],METHODS[1])]:lines +=[f'**{method} − {ref}**','',table(pair_table('all',18,method,ref)),'']
    lines+=['2025 年恢复收益保留：','']
    retention=[]
    for mo in [0,6,12,18]:
        f=pairs[(pairs.scope=='2025')&pairs.months.eq(mo)&pairs.state.eq('R')&pairs.reference.eq('Pooled_AJ')].set_index('method')
        old=float(f.loc['Frozen_Tuned_linear','difference'])
        for method in METHODS[1:4]:
            d=float(f.loc[method,'difference']);retention.append(dict(months=mo,method=method,recovery_difference=d,frozen_linear_difference=old,gain_retained_fraction=d/old if old<0 else np.nan))
    csv(out/'recovery_gain_retained.csv',retention);lines += [table(pd.DataFrame(retention)),'','该比率只描述同一评价样本上的收益量，不是因果分解。新版本使用 raw 候选、重新拟合保护后的单步长并加恢复分项约束；不能把全部差异仅归于终点截幅。','']
    lines += ['## 2. 叶支持与修正方向','',table(tune[['year','branch','lambda_','upper','companies']]),'',table(sup),'',table(route[route.months.eq(-1)]),'',
      '有效公司数仅包括选定 ER 中非完全无知且未被关闭的 OOB 近期面板；两个面板公司去重且互斥。r=0 时有效公司数为 0，即便历史面板曾有公司。折扣是收缩规则，不是证据正确概率。-1 为全部评价路由；0 为完整可观察评分路由，其余为成熟自然月样本。路径不是独立样本。',
      '', 'ER_unit_direction_diagnostics.csv 给出采用前修正方向的 A、C：ΔL=2λC+λ²A。C≥0 时该固定正方向不能严格改善该分项历史损失。single_panel_loss_contributions.csv 将实际 ER 增量按 0/1/2 个有效面板分解；平方交叉乘积对称分摊，各项和严格等于总体差。这是描述性归因，不是移除面板的反事实。','']
    lines += ['## 3. 四原始来源的双分项约束','',
      'P/N/O/A 四原始曲线在原 5 折 OOF 上形成联合二次损失，保留候选误差交叉项。连续单纯形拟合使 D、R 各自不劣于 OOF Pooled，后续 ER 与普通增量也以相同 OOF 基线设分项约束。λ=0 可行，故同样本经验联合损失不增；该结论不推广到未来公司。选后 OOF 是训练目标，不是独立验证。','']
    qrows=[]
    for y in CFG['years']:
        q=json.loads((root/f'year_{y}/audit/constrained_fit.json').read_text());r=q['fit'];m=q['maximin']
        qrows.append(dict(year=y,**dict(zip(['wP','wN','wO','wA'],r['weights'])),delta_D=r['difference'][1],delta_R=r['difference'][2],delta_joint=r['difference'][3],max_common_absolute_gain=m['maximin_gain']))
    csv(out/'constrained_optimization.csv',qrows);lines += [table(pd.DataFrame(qrows)),'',
      'attainable_frontier.csv 为预定 11 个退市/恢复权衡目标的可达边界样点，不是全部可行集。最大共同改善为零不能直接证明唯一可行预测是 Pooled；需区分无严格双改善与预测唯一性。','']
    for method,ref in [(METHODS[4],METHODS[0]),(METHODS[5],METHODS[4]),(METHODS[6],METHODS[4])]:lines += [f'**{method} − {ref}，全年度完整曲线**','',table(pair_table('all',0,method,ref)),'']
    lines += ['## 4. 核验和适用范围','',
      f"所有保护方法的退市叶 CIF 与森林预测逐点精确等于 Pooled，所有同口径退市评分差为 0。q 最大为 {int(struct.q_max.max())}；最大精确二阶重构误差 {max(struct.reconstruction_error.max(),struct.component_error.max()):.3g}，最大概率和误差 {struct.probability_error.max():.3g}。树权重仍为 1/96（3 成员×32 树）。复用旧训练输入构造同一乘积 Q，不引入额外变量。",
      '', '共同支持长度来自冻结缓存，不延长无支持尾部。固定叶曲线的非负性、CIF 单调性、概率和与 q≤2 是代数性质；恢复与联合损失改善不是结构保证。旧验收 24 家等公司已被看过，仅列回顾性附表，原 Guarded_ER 决策不改写。95% 区间为固定模型公司配对 bootstrap 描述区间（1000 次），不含模型再训练或调参不确定性，未作多重比较修正。',
      '', '## 5. 分年度和期限附表','', '2024on 与逐年所有分项见 paired_comparisons.csv；24 个月缺少 2025 年成熟支持，不填 2025 的分数。2025 年 18 个月仅 201 条成熟周、52 家公司，代表这些较早周的预测，不代表全年所有周均成熟。', '']
    for scope in ['2023','2024','2025','2024on']:
        f=pairs[(pairs.scope==scope)&pairs.months.isin([6,12,18,24])&pairs.method.eq(METHODS[2])&pairs.reference.eq(METHODS[1])]
        lines += [f'**{scope}：ER 增量相对普通保护组合**','',table(f[['months','state','difference','CI_low','CI_high','companies']]),'']
    lines += ['## 6. 执行、失败与复跑','',
      '首轮作业 2982、2984 完成；2983 在预定最大共同改善量诊断中触发 SLSQP 未收敛断言（Positive directional derivative for linesearch）。没有放宽断言，也没有接受该失败解。原运行目录和日志保留。求解器修订的构造自检还记录了 NumPy 标量转换 TypeError、锥求解 optimal_inaccurate，以及从近似边界点启动精修时的线搜索失败；这些自检失败均发生在新一轮真实计算之前。最终先用 CLARABEL 构造候选，将初值沿通向 Pooled 的线段移入可行域，再用原精度 SLSQP 精修，并独立检查凸问题的 KKT 残差。锥求解的近似状态只作为初值记录，不能单独通过验收。全部年度在新的 run_final 目录复算。目标、约束、c、数据、候选、评分期限和科学核验阈值保持不变。求解器修订依据解析自检与数值诊断，不根据评价效果。Lemon 直接下载依赖失败，改由 Oliver 下载轮子包后离线装入项目独立环境；旧环境未改动。',
      '', '作业编号、状态、运行时间见 slurm_jobs.csv；执行入口为 reproduce.sh，详见源码 README_ZH.md。原始私有记录、预测、路由与公司分解只留在 Lemon。公开包仅含代码、汇总、核验记录、运行日志和依赖说明。']
    (out/'execution_notes_zh.md').write_text('\n'.join(lines)+'\n')
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,3,figsize=(13,4))
    for ax,state in zip(axes,['D','R','joint']):
        for method in METHODS[:4]:
            f=scores[(scores.scope=='all')&scores.state.eq(state)&scores.method.eq(method)&scores.months.isin([6,12,18,24])];ax.plot(f.months,f.IBS,'o-',label=method)
        ax.set(title=state,xlabel='Natural-month horizon',ylabel='Company-equal IBS',xticks=[6,12,18,24])
    axes[-1].legend(fontsize=6);fig.tight_layout();fig.savefig(out/'protected_comparison.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(12,3.5))
    for ax,y in zip(axes,CFG['years']):
        f=front[front.year.eq(y)];ax.plot(f.IBS_D,f.IBS_R,'o-');ax.set(title=str(y),xlabel='OOF D IBS',ylabel='OOF R IBS')
    fig.tight_layout();fig.savefig(out/'attainable_losses.png',dpi=170);plt.close(fig)

def finish(root,prev,v):
    audit_oof(root,prev,v);pairs,scores=compare_results(root,prev,v);diagnostics(root,prev,v);report(root,pairs,scores);preserve(root,prev,'after')
    js(root/'audit/final_verification.json',dict(status='passed',forests_trained=0,no_test_selection=True,all_analysis_retrospective=True,primary_D_bitwise_identity=True,OOF_quadratics_recomputed=True))
    print('FINISH PASSED',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--previous',type=Path,required=True);p.add_argument('--v1-root',type=Path,required=True);a=p.parse_args();finish(a.run,a.previous,a.v1_root)
