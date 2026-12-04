"""Fixed descriptive comparisons; no fitting or selection on evaluation outcomes."""
import argparse,json
from common import *
from audit import local_artifact

def table(df):
 def fmt(x):
  if isinstance(x,(float,np.floating)):return f'{x:.6f}' if np.isfinite(x) else 'NA'
  return str(x).replace('|','/').replace('\n',' ')
 return '\n'.join(['| '+' | '.join(df.columns)+' |','| '+' | '.join(['---']*len(df.columns))+' |']+['| '+' | '.join(fmt(x) for x in row)+' |' for row in df.itertuples(index=False,name=None)])

def run(root,v):
 out=root/'compare';out.mkdir(exist_ok=False);frames=[];cert=[];summaries={n:[] for n in ['tuning','parameters','linear_weights','selected_evidence_summary','structural_verification','maturity','selection_surface']};training=[];independent=[];sources=[];reliability=[];split=[];OOF=[]
 assert json.loads((root/'audit/independent_audit.json').read_text())['status']=='passed'
 for y in CFG['years']:
  p=root/f'year_{y}';full=root/f'contexts/{y}_full'
  for name in ['selection','tuning','certification','verification','score_check','full_entrypoint']:assert json.loads((p/f'audit/{name}.json').read_text())['status']=='passed'
  decision=json.loads((p/'audit/certification.json').read_text());cert.append(decision)
  for name in summaries:summaries[name].append(pd.read_csv(p/f'results/{name}.csv'))
  roles=pd.read_csv(p/'private/company_roles.csv',dtype={'code':str});split.append(dict(year=y,train_companies=int(roles.role.eq('train').sum()),recent_train_companies=int((roles.role.eq('train')&roles.recent).sum()),tune_companies=int(roles.role.eq('tune').sum()),certify_companies=int(roles.role.eq('certify').sum())))
  for fold in [-1,0,1,2,3,4]:
   c=root/f'contexts/{y}_{"full" if fold<0 else "fold"+str(fold)}';assert json.loads((c/'audit/verification.json').read_text())['status']=='passed';training.append(pd.read_csv(c/'results/training.csv'))
   if fold>=0:OOF.append(pd.read_csv(c/'results/oof_scores.csv'))
  rel=pd.read_csv(full/'results/local_reliability.csv')
  for variant,f in rel.groupby('variant'):reliability.append(dict(year=y,variant=variant,modules=len(f),zero_reliability=int(f.reliability.eq(0).sum()),median_companies=f.n_companies.median(),mean_reliability=f.reliability.mean()))
  base=pd.read_parquet(p/'private/certify_scores_Pooled_AJ.parquet').set_index('code');codes=base.index
  draw=np.random.default_rng(np.random.SeedSequence([CFG['bootstrap_seed'],y,991])).integers(len(codes),size=(CFG['bootstrap_reps'],len(codes)))
  for method in CFG['methods']:
   f=pd.read_parquet(p/f'private/certify_scores_{method}.parquet').set_index('code').loc[codes];delta=(f.full-base.full).to_numpy();lo,hi=np.quantile(delta[draw].mean(1),[.025,.975]);independent.append(dict(year=y,method=method,reference='Pooled_AJ',IBS=f.full.mean(),difference=delta.mean(),relative=delta.mean()/base.full.mean(),CI_low=lo,CI_high=hi,companies=len(codes)))
   frames.append(pd.read_parquet(p/f'private/scores_{y}_{method}.parquet'))
  selected=json.loads((p/'audit/selection.json').read_text())['selected']['CURVE'];index=int(selected.split('_')[1]);d=pd.read_parquet(full/'private/evidence_diagnostics.parquet');d=d[d.param.eq(index)].sort_values('leaf');routes=local_artifact(p/'private/test_routes.npz')['routes'];w=d[['P_weight','N_weight','O_weight','A_weight']].to_numpy()[routes].mean(1)
  # Company-equal all-route description, independent of evaluation event labels.
  pred=local_artifact(p/f'private/predictions_{y}_Pooled_AJ.npz');allrows=pd.read_parquet(v/f'baseline/data/{y}_test_rows.parquet',columns=['row_id','code']);assert np.array_equal(allrows.row_id,pred['row_ids'])
  cids=allrows.code.to_numpy();cw=pd.DataFrame(w,columns=['P','N','O','A']);cw['code']=cids;mean=cw.groupby('code')[['P','N','O','A']].mean().mean()
  tune=pd.read_csv(p/'results/tuning.csv');gamma=float(tune[tune.branch.eq('ER')].gamma.item())
  for method,g in [('ER_shared_curve',1.),('Tuned_ER',gamma),('Guarded_ER',decision['gamma_deployed'])]:
   vals=g*mean.to_numpy();vals[0]+=1-g;sources.append(dict(year=y,method=method,scope='all_evaluation_routes_company_equal',companies=len(np.unique(cids)),weeks=len(cids),P_weight=vals[0],N_weight=vals[1],O_weight=vals[2],A_weight=vals[3]))
 data=pd.concat(frames,ignore_index=True);assert data.groupby('code').year.nunique().max()==1
 for (y,mo),g in data.groupby(['year','months']):
  b=g[g.method.eq('Pooled_AJ')].sort_values('row_id')
  for method,f in g.groupby('method'):
   f=f.sort_values('row_id');assert np.array_equal(f.row_id,b.row_id) and np.array_equal(f.h_days,b.h_days)
   assert np.array_equal(f[['observed_S','observed_D','observed_R']],b[['observed_S','observed_D','observed_R']])
 cols=[f'{m}_{s}' for m in ['IBS','Brier','prediction','observed'] for s in STATES];comp=data.groupby(['year','months','method','code'])[cols].mean().reset_index();comp['weeks']=data.groupby(['year','months','method','code']).size().to_numpy()
 scopes={'all':[2023,2024,2025],'2024on':[2024,2025],**{str(y):[y] for y in CFG['years']}};scores=[];pairs=[]
 comparisons=[(m,'Pooled_AJ') for m in CFG['methods'] if m!='Pooled_AJ']+[
  ('ER_local_anchor','ER_local_uniform'),('ER_shared_conditional','ER_local_anchor'),('ER_shared_curve','ER_shared_conditional'),('ER_shared_curve','Linear_curve'),('Tuned_ER','Tuned_linear')]
 for scope,years in scopes.items():
  for mo,g in comp[comp.year.isin(years)].groupby('months'):
   base=g[g.method.eq('Pooled_AJ')].set_index('code').sort_index();codes=base.index;by={m:f.set_index('code').loc[codes] for m,f in g.groupby('method')}
   draw=np.random.default_rng(np.random.SeedSequence([CFG['bootstrap_seed'],int(mo),sum(years)])).integers(len(codes),size=(CFG['bootstrap_reps'],len(codes)))
   for method,f in by.items():
    for state in STATES:
     pred=f[f'prediction_{state}'].mean();obs=f[f'observed_{state}'].mean();scores.append(dict(scope=scope,months=int(mo),method=method,state=state,IBS=f[f'IBS_{state}'].mean(),Brier=f[f'Brier_{state}'].mean(),prediction=pred,observed=obs,O_over_E=obs/pred if pred>0 else np.nan,companies=len(codes),weeks=int(f.weeks.sum())))
   for method,ref in comparisons:
    f,b=by[method],by[ref]
    for state in STATES:
     delta=(f[f'IBS_{state}']-b[f'IBS_{state}']).to_numpy();lo,hi=np.quantile(delta[draw].mean(1),[.025,.975]);den=b[f'IBS_{state}'].mean();pairs.append(dict(scope=scope,months=int(mo),method=method,reference=ref,state=state,difference=delta.mean(),relative=delta.mean()/den if den>0 else np.nan,CI_low=lo,CI_high=hi,companies=len(codes)))
 scores=pd.DataFrame(scores);pairs=pd.DataFrame(pairs)
 for name,frames_ in summaries.items():csv(out/f'{name}.csv',pd.concat(frames_))
 for name,obj in [('scores',scores),('paired_comparisons',pairs),('certification',cert),('independent_validation',independent),('split_summary',split),('training',pd.concat(training)),('OOF_fold_scores',pd.concat(OOF)),('source_weights',sources),('local_reliability_summary',reliability)]:csv(out/f'{name}.csv',obj)
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 fig,ax=plt.subplots(1,2,figsize=(12,4.5))
 for m in ['Pooled_AJ','ER_local_uniform','ER_local_anchor','ER_shared_conditional','ER_shared_curve','Tuned_ER','Tuned_linear']:
  f=scores[(scores.scope=='all')&(scores.state=='joint')&(scores.method==m)&scores.months.isin([6,12,18])];ax[0].plot(f.months,f.IBS,'o-',label=m)
 ax[0].set(xlabel='Natural-month horizon',ylabel='Company-equal joint IBS',xticks=[6,12,18]);ax[0].legend(fontsize=7)
 src=pd.DataFrame(sources);bt=np.zeros(3)
 for name in ['P','N','O','A']:
  vals=src[src.method=='ER_shared_curve'][name+'_weight'].to_numpy();ax[1].bar(CFG['years'],vals,bottom=bt,label=name);bt+=vals
 ax[1].set(xlabel='Deployment year',ylabel='Mean ER action weight',xticks=CFG['years'],ylim=(0,1));ax[1].legend();fig.tight_layout();fig.savefig(out/'comparison.png',dpi=180);plt.close(fig)
 fig,axes=plt.subplots(1,3,figsize=(12,3.5))
 surface=pd.concat(summaries['selection_surface'])
 for ax,y in zip(axes,CFG['years']):
  g=surface[(surface.year==y)&surface.family.eq('CURVE')];Z=np.full((5,3),np.nan)
  for row in g.itertuples():
   i=int(row.method.split('_')[1]);Z[i//3,i%3]=row.objective
  im=ax.imshow(Z,aspect='auto');fig.colorbar(im,ax=ax);ax.set(xticks=range(3),xticklabels=['1','.1','.01'],yticks=range(5),yticklabels=['0','.25','.5','.75','1'],xlabel='tau',ylabel='r',title=str(y))
 fig.tight_layout();fig.savefig(out/'OOF_surface.png',dpi=180);plt.close(fig)
 js(out/'comparison_check.json',dict(status='passed',methods=len(CFG['methods']),evaluation_weeks=int(data.drop_duplicates(['year','row_id']).shape[0]),matching_rows_and_maturity=True,company_equal_after_week_average=True,bootstrap_reps=CFG['bootstrap_reps'],bootstrap_scope='fixed fitted models; descriptive; no multiple-comparison adjustment'))
 print('COMPARE COMPLETE',len(scores),len(pairs),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--v1-root',type=Path,required=True);a=p.parse_args();run(a.run,a.v1_root)
