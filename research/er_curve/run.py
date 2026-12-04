"""Whole-pipeline company cross-fitting, fixed parameter grids, held-out readout/adoption."""
import argparse,time,json,shutil
from copy import deepcopy
from types import SimpleNamespace
from datetime import datetime,timezone
from common import *
from network import fit as fit_network
sys.path.append(str(HERE.parent/'er_safe'))
from mixture import company_coefficients,optimum,certify,score_curves


def stamp():return datetime.now(timezone.utc).isoformat()
def inputs(v,y):
 d=load(v/f'baseline/data/{y}_train.npz');rows=pd.read_parquet(v/f'baseline/data/{y}_train_rows.parquet',columns=TRAIN_COLS)
 assert np.array_equal(rows.row_id,d['row_ids']) and np.array_equal(rows.code.astype(str),d['groups'])
 assert np.array_equal(rows.annual_event,d['event']) and np.allclose(rows.annual_time,d['time'],rtol=0,atol=1e-9)
 cap=(pd.Timestamp(f'{y}-01-01',tz='Asia/Shanghai')-pd.to_datetime(rows.observed_at)).dt.total_seconds().to_numpy()/86400
 assert (d['time']<=cap+1e-8).all() and not np.any((d['event']==0)&(d['time']<cap-1e-8))
 return d,rows,cap

def route_forests(forests,X):
 parts=[];offset=0
 for f in forests:
  routes,_,loc=f.leaf_encoding(X);parts.append(routes+offset);offset+=len(loc)
 return np.concatenate(parts,axis=1)
def fload(context):return [WeightedForest.load_npz(context/f'private/models/seed{s}.npz') for s in CFG['seeds']]

def context(v,previous,root,y,fold):
 started=time.time();name='full' if fold<0 else f'fold{fold}';out=root/f'contexts/{y}_{name}';out.mkdir(parents=True,exist_ok=False)
 for d in ['private','audit','results']:(out/d).mkdir()
 (out/'private/models').mkdir()
 source,rows,cap=inputs(v,y);firm=groups(rows,y);role=rows.code.map(firm.set_index('code').role).to_numpy();folds=rows.code.map(firm.set_index('code').fold).to_numpy()
 a=role=='train';train=a if fold<0 else a&(folds!=fold);held=a&(folds==fold) if fold>=0 else np.zeros(len(rows),bool)
 assert train.any() and set(rows.loc[train,'code']).isdisjoint(rows.loc[~train,'code'])
 assert not np.any(train&(role!='train'))
 data={k:z[train] for k,z in source.items()};drows=rows.loc[train].reset_index(drop=True);X=data['X_B'];ids=np.unique(data['groups']);forests=[];records=[]
 source_cfg=json.loads((v/'config.json').read_text())
 for seed in CFG['seeds']:
  start=time.time();cfg=ForestConfig(**dict(source_cfg['forest_config'],seed=seed));cuts=weighted_cuts(X,data['weight'],cfg.n_thresholds,source_cfg['extra_fixed_cuts'])
  model=out/f'private/models/seed{seed}.npz'
  if fold<0:
   origin=previous/f'year_{y}/private/training_input/baseline/models/{y}_B_{seed}.npz';shutil.copyfile(origin,model);f=WeightedForest.load_npz(model)
   assert np.array_equal(f.company_ids_,ids) and all(np.array_equal(u,w) for u,w in zip(f.shared_cuts_,cuts))
  else:
   f=WeightedForest(cfg).fit_weighted(X,data['time'],data['event'],data['groups'],data['weight'],cuts,schedules(X.shape[1],cfg));f.save_npz(model)
  reload=WeightedForest.load_npz(model);probe=X[np.unique(np.linspace(0,len(X)-1,31,dtype=int))]
  testtimes=np.arange(30,min(data['time'].max(),1000)+1,30);error=float(abs(f.predict(probe,testtimes)-reload.predict(probe,testtimes)).max());assert error==0 and f.audit()['max_path_variables']<=2
  assert np.array_equal(f.company_ids_,ids)
  for ti in range(32):
   rng=np.random.default_rng(np.random.SeedSequence([seed,ti,0]));assert np.array_equal(f.bootstrap_counts_[ti],np.bincount(rng.integers(len(ids),size=len(ids)),minlength=len(ids)))
  records.append(dict(year=y,fold=fold,seed=seed,trained=fold>=0,training_companies=len(ids),training_rows=len(X),held_companies=rows.loc[held,'code'].nunique(),seconds=time.time()-start,model_sha256=digest(model),reload_error=error))
  forests.append(f);print('FOREST',y,fold,seed,'seconds',time.time()-start,flush=True)
 csv(out/'results/training.csv',records)
 np.savez_compressed(out/'private/roles.npz',training_row_ids=rows.loc[train,'row_id'].to_numpy(),training_companies=ids,held_row_ids=rows.loc[held,'row_id'].to_numpy(),held_companies=rows.loc[held,'code'].unique(),outer_tune=firm.loc[firm.role.eq('tune'),'code'].to_numpy(str),outer_certify=firm.loc[firm.role.eq('certify'),'code'].to_numpy(str))
 model=fit_network(data,drows,forests,out,y);edges=model['edges'];curves=model['curves'];methods=model['methods']
 np.savez_compressed(out/'private/network.npz',edges=edges,curves=curves,methods=methods,basis=model['basis'])
 summary=[]
 if fold>=0:
  val=held&(rows.entry_year.to_numpy()>=y-3);assert val.any();dr=rows.loc[val];routes=route_forests(forests,source['X_B'][val])
  frames=[]
  for j,m in enumerate(methods):
   P=forest_predict(curves[j],routes);Q=forest_predict(model['conditional_q'][int(m.split('_')[1])],routes) if m.startswith('COND_') else None
   f=company_scores(P,edges,cap[val],dr.annual_time.to_numpy(),dr.annual_event.to_numpy(),dr.code.to_numpy(),Q).reset_index();f['method']=m;f['year']=y;f['fold']=fold
   frames.append(f);summary.append(dict(year=y,fold=fold,method=m,full_objective=f.full.mean(),conditional_objective=f.conditional.mean(),companies=len(f),weeks=int(val.sum()),support_days=edges[-1]))
  pd.concat(frames).to_parquet(out/'private/oof_company_scores.parquet',index=False)
  np.savez_compressed(out/'private/validation_routes.npz',routes=routes,row_ids=dr.row_id.to_numpy(),company_ids=dr.code.to_numpy(str))
  csv(out/'results/oof_scores.csv',summary)
 else:
  old=load(previous/f'year_{y}/private/model_{y}.npz');assert np.array_equal(edges,old['edges'])
  err=float(abs(curves[0]-old['curves'][0]).max());assert err<1e-12,(y,err)
  js(out/'audit/baseline_regression.json',dict(status='passed',max_full_leaf_curve_error=err,previous_safe_same_final_forests=True))
 js(out/'audit/verification.json',dict(status='passed',year=y,fold=fold,fit_seconds=time.time()-started,training_companies=len(ids),held_companies=int(rows.loc[held,'code'].nunique()),
   all_held_and_outer_tune_certify_excluded=True,cutpoints_reference_bootstrap_labels_training_only=True,max_probability_sum_error=float(abs(curves.sum(-1)-1).max()),max_path_variables=2,
   source_column_whitelist=TRAIN_COLS,evaluation_year_labels_not_loaded=True,OOF_predictions_are_fixed_candidate_predictions_not_unbiased_selected_model_scores=True))
 print('CONTEXT_COMPLETE',y,fold,'seconds',time.time()-started,flush=True)


def select_params(root,y):
 frames=[pd.read_parquet(root/f'contexts/{y}_fold{k}/private/oof_company_scores.parquet') for k in range(5)];f=pd.concat(frames,ignore_index=True)
 assert f.groupby(['method','code']).size().max()==1
 vals=f.groupby('method').agg(full=('full','mean'),conditional=('conditional','mean'),companies=('code','nunique')).reset_index();selected={};records=[]
 for family,metric in [('COND','conditional'),('CURVE','full'),('LINEAR','full')]:
  g=vals[vals.method.str.startswith(family+'_')].copy();best=g[metric].min();ties=g[g[metric]<=best+CFG['tie_tolerance']]
  def key(m):
   i=int(m.split('_')[1])
   if family=='LINEAR':
    z=CFG['linear_grid'][i];v=(z['N'],z['O'],z['A']);return (sum((x-1/3)**2 for x in v),*v)
   p=CFG['parameters'][i];return (p['r'],-p['tau'])
  method=min(ties.method,key=key);selected[family]=method
  for _,row in g.iterrows():records.append(dict(year=y,family=family,method=row.method,selection_metric=metric,objective=row[metric],companies=int(row.companies),selected=row.method==method,tied=row.method in set(ties.method)))
 return selected,records


def mix_tuning(P0,P1,edges,cap,rows):
 h=np.minimum(cap,edges[-1]);co=company_coefficients(P0,P1,edges,h,rows.annual_time.to_numpy(),rows.annual_event.to_numpy(),rows.code.to_numpy())
 A=float(co.A.mean());B=float(co.B.mean());g=optimum(A,B);L0=float(co.L0.mean());L=L0+2*g*B+g*g*A;assert L<=L0+1e-10
 direct=score_curves((1-g)*P0+g*P1,edges,h,rows.annual_time.to_numpy(),rows.annual_event.to_numpy())[0][:,3]
 check=pd.DataFrame(dict(code=rows.code,loss=direct)).groupby('code').loss.mean().mean();assert abs(check-L)<1e-10
 return g,co,dict(gamma=g,A=A,B=B,Pooled_objective=L0,tuned_objective=L,improvement=L0-L,companies=len(co),weeks=len(rows),direct_error=abs(check-L))


def structure(out,y,forests,X,C,edges):
 trees=[];li=0
 for f in forests:
  for tree in f.trees_:
   nt=deepcopy(tree)
   for n in nt:
    if 'cif' in n:n['cif']=C[0,li];li+=1
   trees.append(nt)
 assert li==C.shape[1];fake=SimpleNamespace(trees_=trees,grid_=edges,n_features_=X.shape[1],audit=lambda:{'max_path_variables':2})
 template=CIFExpansion.from_forest(fake,X);probe=X[np.unique(np.linspace(0,len(X)-1,64,dtype=int))];probe=np.r_[probe,np.full((1,X.shape[1]),np.nan)]
 routes=route_forests(forests,probe);records=[]
 for mi,m in enumerate(CFG['methods']):
  ex=deepcopy(template);ex.coefficients=C[mi]/96;ex.mu=np.einsum('i,itk->tk',ex.mass.prod(1),ex.coefficients);ex._index()
  actual=forest_predict(C[mi],routes);err=float(abs(actual-ex.predict(probe)).max())
  rec=np.broadcast_to(ex.mu,(len(probe),*ex.mu.shape)).copy()
  for j in ex.mains:rec+=ex.component(probe,(j,))
  for pair in ex.pairs:rec+=ex.component(probe,pair)
  cerr=float(abs(rec-ex.predict(probe)).max());assert max(err,cerr)<1e-10
  assert C[mi].min()>-1e-12 and abs(C[mi].sum(-1)-1).max()<1e-12 and np.diff(C[mi,...,1:],axis=-2).min()>-1e-12
  ex.save(out/f'private/expansion_{m}.npz');records.append(dict(year=y,method=m,q_max=int((ex.features>=0).sum(1).max()),reconstruction_error=err,component_error=cerr,max_probability_sum_error=float(abs(C[mi].sum(-1)-1).max()),support_days=edges[-1]))
 csv(out/'results/structural_verification.csv',records)
 js(out/'audit/verification.json',dict(status='passed',max_reconstruction_error=max(max(x['reconstruction_error'],x['component_error']) for x in records),max_probability_sum_error=max(x['max_probability_sum_error'] for x in records),q_max=2,outer_tree_weight=1/96,reference_training_only=True))


def evaluation(v,out,y,C,edges,forests,training_codes):
 start=stamp();assert (out/'audit/certification.json').exists()
 X=load(v/f'baseline/data/{y}_test.npz')['X_B'];d=pd.read_parquet(v/f'baseline/data/{y}_test_rows.parquet',columns=['row_id','code','landmark','annual_time','annual_event','administrative_cutoff']);assert set(d.code).isdisjoint(training_codes)
 routes=route_forests(forests,X);np.savez_compressed(out/'private/test_routes.npz',routes=routes,row_ids=d.row_id.to_numpy())
 obs=pd.to_datetime(d.landmark)+pd.Timedelta(hours=15);end=pd.to_datetime(d.administrative_cutoff)+pd.Timedelta(hours=23,minutes=59,seconds=59)
 t=d.annual_time.to_numpy();event=d.annual_event.to_numpy();summary=[];maturity=[]
 for mi,m in enumerate(CFG['methods']):
  P=forest_predict(C[mi],routes);assert abs(P.sum(-1)-1).max()<1e-12
  np.savez_compressed(out/f'private/predictions_{y}_{m}.npz',edges=edges,states=P,row_ids=d.row_id.to_numpy())
  frames=[]
  for mo in CFG['months']:
   h=((pd.to_datetime(d.landmark)+pd.DateOffset(months=mo))-pd.to_datetime(d.landmark)).dt.days.to_numpy(float);mature=(obs+pd.to_timedelta(h,unit='D')<=end).to_numpy();mask=mature&(h<=edges[-1]);assert not np.any(mask&(event==0)&(t<h))
   vals=score_curves(P[mask],edges,h[mask],t[mask],event[mask]) if mask.any() else [np.empty((0,4))]*4
   f=d.loc[mask,['row_id','code','landmark']].copy();f['year']=y;f['months']=mo;f['method']=m;f['h_days']=h[mask]
   for metric,z in zip(['IBS','Brier','prediction','observed'],vals):
    for k,s in enumerate(STATES):f[f'{metric}_{s}']=z[:,k]
   frames.append(f)
   if mi==0:maturity.append(dict(year=y,months=mo,companies=d.loc[mask,'code'].nunique(),weeks=int(mask.sum()),calendar_mature_weeks=int(mature.sum()),unsupported_weeks=int((mature&~mask).sum())))
   for s in STATES:
    g=f.groupby('code')[[f'{metric}_{s}' for metric in ['IBS','Brier','prediction','observed']]].mean()
    summary.append(dict(year=y,months=mo,method=m,state=s,companies=len(g),weeks=len(f),**{metric:float(g[f'{metric}_{s}'].mean()) for metric in ['IBS','Brier','prediction','observed']}))
  pd.concat(frames,ignore_index=True).to_parquet(out/f'private/scores_{y}_{m}.parquet',index=False)
 csv(out/'results/scores.csv',summary);csv(out/'results/maturity.csv',maturity)
 js(out/'audit/score_check.json',dict(status='passed',evaluation_started_at_utc=start,evaluation_weeks=len(d),no_test_company_in_training_tuning_certification=True,decisions_locked_before_test=True))


def finalize_year(v,root,y):
 started=time.time();out=root/f'year_{y}';out.mkdir(exist_ok=False)
 for p in ['private','results','audit']:(out/p).mkdir()
 sel,grid=select_params(root,y);csv(out/'results/selection_surface.csv',grid);js(out/'audit/selection.json',dict(status='passed',selected=sel,selected_at_utc=stamp(),OOF_candidate_count=len(grid)))
 source,rows,cap=inputs(v,y);firm=groups(rows,y);role=rows.code.map(firm.set_index('code').role).to_numpy();firm.to_csv(out/'private/company_roles.csv',index=False)
 context=root/f'contexts/{y}_full';z=load(context/'private/network.npz');edges=z['edges'];allC=z['curves'];idx={m:i for i,m in enumerate(z['methods'])};forests=fload(context)
 names=['Pooled_AJ','ER_local_uniform','ER_local_anchor',sel['COND'],sel['CURVE'],sel['LINEAR']];C=[allC[idx[m]] for m in names]
 tune=role=='tune';tr=route_forests(forests,source['X_B'][tune]);P0=forest_predict(C[0],tr);tuning=[];gammas={}
 for name,j in [('ER',4),('linear',5)]:
  P1=forest_predict(C[j],tr);g,co,record=mix_tuning(P0,P1,edges,cap[tune],rows.loc[tune].reset_index(drop=True));gammas[name]=g;record.update(year=y,branch=name);tuning.append(record);co.to_parquet(out/f'private/tune_{name}_coefficients.parquet')
  np.savez_compressed(out/f'private/tune_{name}.npz',P0=P0,P1=P1,edges=edges,horizon=np.minimum(cap[tune],edges[-1]),time=source['time'][tune],event=source['event'][tune],codes=source['groups'][tune])
 csv(out/'results/tuning.csv',tuning);js(out/'audit/tuning.json',dict(status='passed',gammas=gammas,locked_at_utc=stamp()))
 C.extend([(1-gammas['ER'])*C[0]+gammas['ER']*C[4],(1-gammas['linear'])*C[0]+gammas['linear']*C[5]])
 val=role=='certify';vr=route_forests(forests,source['X_B'][val]);P0=forest_predict(C[0],vr);P1=forest_predict(C[4],vr)
 co=company_coefficients(P0,P1,edges,np.minimum(cap[val],edges[-1]),source['time'][val],source['event'][val],source['groups'][val])
 g=gammas['ER'];delta=2*g*co.B+g*g*co.A;decision=certify(delta.to_numpy(),g,CFG['certificate']['alpha_per_year']);decision.update(year=y,gamma_tuned=g,locked_at_utc=stamp(),status='passed');js(out/'audit/certification.json',decision)
 co['delta_tuned']=delta;co.to_parquet(out/'private/certify_ER_coefficients.parquet');np.savez_compressed(out/'private/certify_ER.npz',P0=P0,P1=P1,edges=edges,horizon=np.minimum(cap[val],edges[-1]),time=source['time'][val],event=source['event'][val],codes=source['groups'][val])
 gd=decision['gamma_deployed'];C.append((1-gd)*C[0]+gd*C[4]);C=np.asarray(C)
 np.savez_compressed(out/'private/model.npz',curves=C,edges=edges,methods=CFG['methods'],gamma_ER=g,gamma_linear=gammas['linear'],gamma_deployed=gd)
 # Descriptive independent validation for all branches, with parameters already locked.
 vals=[]
 for j,m in enumerate(CFG['methods']):
  P=forest_predict(C[j],vr);scores=company_scores(P,edges,cap[val],source['time'][val],source['event'][val],source['groups'][val]);scores['method']=m;scores.reset_index().to_parquet(out/f'private/certify_scores_{m}.parquet',index=False)
  vals.append(dict(year=y,method=m,IBS=scores.full.mean(),companies=len(scores),weeks=int(val.sum())))
 csv(out/'results/independent_validation.csv',vals)
 selected_summary=[]
 for family in ['COND','CURVE']:
  i=int(sel[family].split('_')[1]);selected_summary.append(dict(year=y,family=family,index=i,**CFG['parameters'][i]))
 csv(out/'results/parameters.csv',selected_summary);csv(out/'results/linear_weights.csv',[dict(year=y,**CFG['linear_grid'][int(sel['LINEAR'].split('_')[1])])])
 diag=pd.read_parquet(context/'private/evidence_diagnostics.parquet');i=int(sel['CURVE'].split('_')[1]);s=diag[diag.param.eq(i)]
 csv(out/'results/selected_evidence_summary.csv',[dict(year=y,r=CFG['parameters'][i]['r'],tau=CFG['parameters'][i]['tau'],leaves=len(s),Theta_mean=s.Theta_mass.mean(),P_mean=s.P_weight.mean(),N_mean=s.N_weight.mean(),O_mean=s.O_weight.mean(),A_mean=s.A_weight.mean(),active_mean=s.active_modules.mean(),panel0_median=s.panel0_companies.median(),panel1_median=s.panel1_companies.median())])
 structure(out,y,forests,source['X_B'][role=='train'],C,edges);evaluation(v,out,y,C,edges,forests,set(rows.code))
 js(out/'audit/full_entrypoint.json',dict(status='passed',year=y,seconds=time.time()-started,selected=sel,gamma_ER=g,gamma_linear=gammas['linear'],gamma_deployed=gd,no_test_selection=True,no_refit_after_certification=True))
 print('YEAR_FINAL',y,sel,g,gd,flush=True)


if __name__=='__main__':
 p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
 c=s.add_parser('context');c.add_argument('--v1-root',type=Path,required=True);c.add_argument('--previous',type=Path,required=True);c.add_argument('--run',type=Path,required=True);c.add_argument('--year',type=int,required=True);c.add_argument('--fold',type=int,required=True)
 f=s.add_parser('finalize-year');f.add_argument('--v1-root',type=Path,required=True);f.add_argument('--run',type=Path,required=True);f.add_argument('--year',type=int,required=True)
 t=s.add_parser('selftest');t.add_argument('--output',type=Path,required=True)
 a=p.parse_args()
 if a.cmd=='context':context(a.v1_root,a.previous,a.run,a.year,a.fold)
 elif a.cmd=='finalize-year':finalize_year(a.v1_root,a.run,a.year)
 else:
  from selftest import run
  run(a.output)
