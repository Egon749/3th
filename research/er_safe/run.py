"""Independent train/tune/certify experiment. All writes require new paths."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from copy import deepcopy
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'code'))
sys.path.insert(0, str(HERE.parent/'vendor'))
sys.path.insert(0, str(HERE/'training'))
from weighted_forest import WeightedForest, ForestConfig, weighted_cuts, schedules
from core import route_metadata, routing_matrix
from exact_decomposition import CIFExpansion, region_indicator
from frozen_scoring import primitive, losses
from mixture import company_coefficients, score_curves, optimum, certify
from er_pipeline import fit_year as fit_er, js, csv, load, digest
CFG = json.loads((HERE/'protocol.json').read_text())
STATES = ['S', 'D', 'R', 'joint']
TRAIN_COLS = ['row_id', 'code', 'entry_year', 'landmark', 'observed_at',
              'annual_event', 'annual_time', 'label_cutoff']


def stamp():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def assignments(rows, year):
    firm = rows[['code', 'entry_year']].drop_duplicates().sort_values('code')
    assert not firm.code.duplicated().any()
    buckets = [int.from_bytes(hashlib.sha256((CFG['outer_split_key']+':'+str(c)).encode()).digest()[:8], 'big') % 5 for c in firm.code]
    firm['bucket'] = buckets
    firm['recent'] = firm.entry_year >= year-3
    firm['role'] = np.where(~firm.recent | (firm.bucket < 3), 'train', np.where(firm.bucket == 3, 'tune', 'certify'))
    return firm


def prepare(v, out, year):
    """Split before fitting; validation features/outcomes never enter the trainer."""
    data = load(v/f'baseline/data/{year}_train.npz')
    rows = pd.read_parquet(v/f'baseline/data/{year}_train_rows.parquet', columns=TRAIN_COLS)
    assert np.array_equal(rows.row_id, data['row_ids'])
    assert np.array_equal(rows.code.astype(str), data['groups'])
    assert np.array_equal(rows.annual_event, data['event'])
    assert np.allclose(rows.annual_time, data['time'], rtol=0, atol=1e-9)
    firms = assignments(rows, year)
    role = rows.code.map(firms.set_index('code').role).to_numpy()
    sets = {r:set(firms.loc[firms.role.eq(r), 'code']) for r in ['train', 'tune', 'certify']}
    assert all(sets[r] for r in sets)
    assert all(sets[a].isdisjoint(sets[b]) for a,b in [('train','tune'),('train','certify'),('tune','certify')])
    cutoff = pd.Timestamp(f'{year}-01-01', tz='Asia/Shanghai')
    cap = (cutoff-pd.to_datetime(rows.observed_at)).dt.total_seconds().to_numpy()/86400
    assert np.all(data['time'] <= cap+1e-8) and cap.min() > 0
    assert not np.any((data['event']==0) & (data['time']<cap-1e-8)), 'Nonadministrative censoring requires audited IPCW'
    firms.to_csv(out/'private/company_roles.csv', index=False)
    fit = role == 'train'
    adapter = out/'private/training_input'
    (adapter/'baseline/data').mkdir(parents=True)
    (adapter/'baseline/models').mkdir()
    (adapter/'cache').mkdir()
    train = {k:z[fit] for k,z in data.items()}
    trainrows = rows.loc[fit].reset_index(drop=True)
    np.savez_compressed(adapter/f'baseline/data/{year}_train.npz', **train)
    trainrows.to_parquet(adapter/f'baseline/data/{year}_train_rows.parquet', index=False)
    p = np.unique(train['groups'], return_counts=True)
    assert np.allclose(train['weight'], 1/p[1][np.searchsorted(p[0], train['groups'])], rtol=0, atol=1e-14)
    summaries=[]
    for r in sets:
        d=rows[role==r]
        summaries.append(dict(year=year, role=r, companies=d.code.nunique(), weeks=len(d),
            recent_companies=d.loc[d.entry_year.ge(year-3),'code'].nunique(),
            D_companies=d.loc[d.annual_event.eq(1),'code'].nunique(),
            R_companies=d.loc[d.annual_event.eq(2),'code'].nunique(),
            no_observed_event_companies=d.loc[d.annual_event.eq(0),'code'].nunique()))
    csv(out/'results/split_summary.csv', summaries)
    js(out/'audit/split.json', dict(status='passed', year=year, split_before_training=True,
        company_sets_pairwise_disjoint=True, cutoff=str(cutoff),
        source_hashes={str(p.relative_to(v)):digest(p) for p in [v/f'baseline/data/{year}_train.npz',v/f'baseline/data/{year}_train_rows.parquet',v/'config.json']},
        no_nonadministrative_censoring=True, no_unclipped_future_outcome_columns_loaded=True,
        counts={r:len(s) for r,s in sets.items()}))
    return adapter, data, rows, role, cap


def train_forests(v, adapter, out, year):
    source_cfg=json.loads((v/'config.json').read_text())
    data=load(adapter/f'baseline/data/{year}_train.npz')
    rows=pd.read_parquet(adapter/f'baseline/data/{year}_train_rows.parquet')
    X=data['X_B']; time_=data['time']; event=data['event']; weights=data['weight']
    edges=np.arange(30, int(np.ceil(time_.max()/30))*30+1, 30, dtype=float)
    records=[]; forests=[]
    for seed in CFG['seeds']:
        start=time.time(); conf=ForestConfig(**dict(source_cfg['forest_config'],seed=seed))
        cuts=weighted_cuts(X,weights,conf.n_thresholds,source_cfg['extra_fixed_cuts'])
        f=WeightedForest(conf).fit_weighted(X,time_,event,data['groups'],weights,cuts,schedules(X.shape[1],conf))
        path=adapter/f'baseline/models/{year}_B_{seed}.npz';f.save_npz(path)
        reloaded=WeightedForest.load_npz(path)
        probes=X[np.unique(np.linspace(0,len(X)-1,31,dtype=int))]
        error=float(abs(f.predict(probes,edges)-reloaded.predict(probes,edges)).max())
        assert error==0 and f.audit()['max_path_variables']<=2
        routes, native, locations=f.leaf_encoding(X)
        ix=np.searchsorted(f.grid_,edges,side='right')-1
        points=native[:,np.maximum(ix,0)].copy();points[:,ix<0]=0
        jumps=np.diff(np.concatenate([np.zeros((len(points),1,2)),points],axis=1),axis=1)
        reference=np.concatenate([jumps[:,:,0],jumps[:,:,1],(1-points[:,-1].sum(1))[:,None]],axis=1)
        assert reference.min()>-1e-12 and abs(reference.sum(1)-1).max()<1e-12
        ci=np.searchsorted(f.company_ids_,data['groups'])
        for ti in range(conf.n_trees):
            rng=np.random.default_rng(np.random.SeedSequence([seed,ti,0]))
            assert np.array_equal(np.bincount(rng.integers(len(f.company_ids_),size=len(f.company_ids_)),minlength=len(f.company_ids_)),f.bootstrap_counts_[ti])
        np.savez_compressed(adapter/f'cache/{year}_final_seed{seed}.npz', edges=edges,
            train_routes=routes, train_indices=np.arange(len(X)),row_ids=rows.row_id.to_numpy(),
            company_ids=rows.code.to_numpy(str), entry_year=rows.entry_year.to_numpy(),
            time=time_,event=event,base_weight=weights,bootstrap_counts=f.bootstrap_counts_,
            company_index=ci,locations=locations,reference=reference)
        records.append(dict(year=year,seed=seed,seconds=time.time()-start,trees=len(f.trees_),leaves=len(locations),
            training_companies=len(f.company_ids_),training_rows=len(X),max_path_variables=f.audit()['max_path_variables'],
            reload_error=error,model_sha256=digest(path),cutpoints_training_only=True,bootstrap_verified=True))
        forests.append(f)
        print('TRAINED',year,seed,'seconds',records[-1]['seconds'],flush=True)
    csv(out/'results/training.csv',records)
    js(out/'audit/training.json',dict(status='passed',forests=3,trees=96,training_only_features_cuts_labels_bootstrap_and_reference=True,grid_training_only=True))
    return forests


def route(X, meta):
    return np.concatenate([route_metadata(X,m,loc,offset) for m,loc,offset in meta],axis=1)


def predict(X, base_curves, meta):
    r=route(X,meta);W=routing_matrix(r,len(base_curves[0]));n=len(X)
    return np.stack([(W@c.reshape(len(c),-1)).reshape(n,c.shape[1],3) for c in base_curves]),r


def supported_objective(P, edges, rows, cap):
    h=np.minimum(cap,edges[-1]);assert h.min()>0
    coeff=company_coefficients(P[0],P[1],edges,h,rows.annual_time.to_numpy(),rows.annual_event.to_numpy(),rows.code.to_numpy())
    return coeff,h


def evaluate_mixture(P, gamma):
    return (1-gamma)*P[0]+gamma*P[1]


def calibration(out, year, X, rows, role, cap, base_curves, edges, meta):
    frames=[];decisions={};preds={}
    # Tune completely before reading/using certification labels in the calculations.
    mask=role=='tune';d=rows.loc[mask].reset_index(drop=True)
    P,r=predict(X[mask],base_curves,meta);co,h=supported_objective(P,edges,d,cap[mask]);A=float(co.A.mean());B=float(co.B.mean());gamma=optimum(A,B)
    L0=float(co.L0.mean());Lopt=L0+2*B*gamma+A*gamma*gamma
    assert Lopt<=L0+1e-10
    direct=score_curves(evaluate_mixture(P,gamma),edges,h,d.annual_time.to_numpy(),d.annual_event.to_numpy())[0][:,3]
    check=pd.DataFrame(dict(code=d.code,loss=direct)).groupby('code').loss.mean().mean()
    assert abs(check-Lopt)<1e-10
    tune=dict(year=year,gamma_tuned=gamma,A=A,B=B,baseline_objective=L0,tuned_objective=Lopt,
              improvement=L0-Lopt,companies=len(co),weeks=len(d),direct_quadratic_error=abs(check-Lopt),
              status='passed',locked_at_utc=stamp())
    js(out/'audit/tuning.json',tune)
    for dataset in ['tune','certify']:
        mask=role==dataset;d=rows.loc[mask].reset_index(drop=True)
        if dataset=='certify':
            P,r=predict(X[mask],base_curves,meta);co,h=supported_objective(P,edges,d,cap[mask])
        co['tuned_delta']=2*gamma*co.B+gamma*gamma*co.A
        co['ER_delta']=2*co.B+co.A
        co.to_parquet(out/f'private/{dataset}_company_coefficients.parquet')
        np.savez_compressed(out/f'private/{dataset}_predictions.npz', P0=P[0],P1=P[1],edges=edges,
            horizon=h,time=d.annual_time.to_numpy(),event=d.annual_event.to_numpy(),codes=d.code.to_numpy(str),row_ids=d.row_id.to_numpy(),routes=r)
        preds[dataset]=(P,h,d,co)
        if dataset=='certify':
            decision=certify(co.tuned_delta.to_numpy(),gamma,CFG['certification']['annual_alpha'])
            decision.update(year=year,gamma_tuned=gamma,alpha=CFG['certification']['annual_alpha'],
                target='recent-company supported observable curves before deployment',locked_at_utc=stamp(),status='passed')
            js(out/'audit/certification.json',decision)
    gd=decision['gamma_deployed']
    for dataset,(P,h,d,co) in preds.items():
        for method,g in [('Pooled_AJ',0.),('ER_symmetric',1.),('Tuned_mix',gamma),('Guarded_mix',gd)]:
            value=co.L0+2*g*co.B+g*g*co.A
            frames.append(dict(year=year,dataset=dataset,method=method,IBS=value.mean(),companies=len(co),weeks=len(d),gamma=g,
                mean_horizon_days=co.horizon.mean(),min_record_horizon_days=h.min(),max_record_horizon_days=h.max()))
    csv(out/'results/supported_curve_objectives.csv',frames)
    return gamma,gd,tune,decision


def expansion_template(forests, curves, edges, X):
    trees=[];idx=0
    for f in forests:
        for tree in f.trees_:
            nodes=deepcopy(tree)
            for node in nodes:
                if 'cif' in node:
                    node['cif']=curves[idx];idx+=1
            trees.append(nodes)
    assert idx==len(curves)
    fake=SimpleNamespace(trees_=trees,grid_=edges,n_features_=X.shape[1],audit=lambda:{'max_path_variables':2})
    return CIFExpansion.from_forest(fake,X)


def verify(out, year, forests, X, all_curves, edges, meta, gamma, guarded):
    methods=CFG['methods'];probe=X[np.unique(np.linspace(0,len(X)-1,64,dtype=int))]
    probe=np.vstack([probe,np.full((1,X.shape[1]),np.nan),np.zeros((1,X.shape[1]))])
    predictions,r=predict(probe,all_curves,meta);template=expansion_template(forests,all_curves[0],edges,X);records=[]
    assert (template.features>=0).sum(1).max()<=2
    for mi,method in enumerate(methods):
        C=all_curves[mi]
        assert np.isfinite(C).all() and C.min()>-1e-12 and abs(C.sum(2)-1).max()<1e-12
        assert np.diff(C[:,:,1:],axis=1).min()>-1e-12
        ex=deepcopy(template);ex.coefficients=C/96;ex.mu=np.einsum('i,itk->tk',ex.mass.prod(1),ex.coefficients);ex._index()
        err=float(abs(predictions[mi]-ex.predict(probe)).max())
        rec=np.broadcast_to(ex.mu,(len(probe),*ex.mu.shape)).copy()
        for j in ex.mains:rec+=ex.component(probe,(j,))
        for pair in ex.pairs:rec+=ex.component(probe,pair)
        ce=float(abs(rec-ex.predict(probe)).max());assert max(err,ce)<1e-10
        file=out/f'private/expansion_{year}_{method}.npz';ex.save(file)
        assert np.array_equal(CIFExpansion.load(file).predict(probe),ex.predict(probe))
        records.append(dict(year=year,method=method,max_path_variables=int((ex.features>=0).sum(1).max()),
            common_support_days=edges[-1],min_probability=C.min(),max_probability_sum_error=abs(C.sum(2)-1).max(),
            min_CIF_increment=np.diff(C[:,:,1:],axis=1).min(),reconstruction_error=err,component_error=ce,outer_weight=1/96))
    assert np.array_equal(all_curves[0],(1-0.)*all_curves[0]+0.*all_curves[1])
    if gamma==0:assert np.array_equal(all_curves[2],all_curves[0])
    if guarded==0:assert np.array_equal(all_curves[3],all_curves[0])
    csv(out/'results/structural_verification.csv',records)
    js(out/'audit/verification.json',dict(status='passed',probability_and_q2_passed=True,baseline_nested_exactly=True,
       full_curve_mix_not_transition_mix=True,fixed_tree_weights=True,reference_training_only=True,
       max_reconstruction_error=max(max(r['reconstruction_error'],r['component_error']) for r in records),
       max_probability_sum_error=max(r['max_probability_sum_error'] for r in records)))


def evaluate(v,out,year,all_curves,edges,meta):
    start=stamp();assert (out/'audit/certification.json').exists()
    X=load(v/f'baseline/data/{year}_test.npz')['X_B']
    d=pd.read_parquet(v/f'baseline/data/{year}_test_rows.parquet',columns=['row_id','code','landmark','annual_time','annual_event','administrative_cutoff'])
    trainroles=pd.read_csv(out/'private/company_roles.csv',dtype={'code':str})
    assert set(d.code).isdisjoint(trainroles.code)
    P,r=predict(X,all_curves,meta)
    np.savez_compressed(out/f'private/test_routes_{year}.npz',routes=r,row_ids=d.row_id.to_numpy())
    obs=pd.to_datetime(d.landmark)+pd.Timedelta(hours=15)
    end=pd.to_datetime(d.administrative_cutoff)+pd.Timedelta(hours=23,minutes=59,seconds=59)
    time_=d.annual_time.to_numpy();event=d.annual_event.to_numpy();summaries=[];coverage=[]
    for mi,method in enumerate(CFG['methods']):
        np.savez_compressed(out/f'private/predictions_{year}_{method}.npz',edges=edges,states=P[mi],row_ids=d.row_id.to_numpy())
        frames=[]
        for m in CFG['months']:
            h=((pd.to_datetime(d.landmark)+pd.DateOffset(months=m))-pd.to_datetime(d.landmark)).dt.days.to_numpy(float)
            mature=(obs+pd.to_timedelta(h,unit='D')<=end).to_numpy();mask=mature&(h<=edges[-1])
            assert not np.any(mask&(event==0)&(time_<h)), 'Nonadministrative censoring'
            vals=score_curves(P[mi,mask],edges,h[mask],time_[mask],event[mask]) if mask.any() else [np.empty((0,4))]*4
            f=d.loc[mask,['row_id','code','landmark']].copy();f['year']=year;f['months']=m;f['method']=method;f['h_days']=h[mask]
            for metric,z in zip(['IBS','Brier','prediction','observed'],vals):
                for k,state in enumerate(STATES):f[f'{metric}_{state}']=z[:,k]
            frames.append(f)
            if mi==0:coverage.append(dict(year=year,months=m,calendar_mature_weeks=int(mature.sum()),unsupported_mature_weeks=int((mature&~mask).sum()),weeks=int(mask.sum()),companies=d.loc[mask,'code'].nunique()))
            for state in STATES:
                g=f.groupby('code')[[f'{metric}_{state}' for metric in ['IBS','Brier','prediction','observed']]].mean()
                summaries.append(dict(year=year,months=m,method=method,state=state,companies=len(g),weeks=len(f),
                    **{metric:float(g[f'{metric}_{state}'].mean()) for metric in ['IBS','Brier','prediction','observed']}))
        pd.concat(frames,ignore_index=True).to_parquet(out/f'private/scores_{year}_{method}.parquet',index=False)
    csv(out/'results/scores.csv',summaries);csv(out/'results/maturity.csv',coverage)
    js(out/'audit/score_check.json',dict(status='passed',evaluation_started_at_utc=start,
        calibration_locked_before_evaluation=True,evaluation_company_count=d.code.nunique(),evaluation_weeks=len(d),
        no_evaluation_company_in_train_tune_certify=True,scoring='unchanged frozen exact-step integration and natural-month maturity'))


def run(v,out,year):
    started=time.time();out.mkdir(exist_ok=False);(out/'private').mkdir();(out/'audit').mkdir();(out/'results').mkdir()
    js(out/'audit/protocol.json',CFG)
    adapter,data,rows,role,cap=prepare(v,out,year)
    forests=train_forests(v,adapter,out,year)
    internal=out/'private/er_fit'
    curves,edges,prefix,tr,alpha,meta=fit_er(adapter,internal,year)
    # Original module order is ER, Linear, Recent, Pooled, Root.
    base=curves[[3,0],:,:prefix];edges=edges[:prefix]
    assert np.isfinite(base).all()
    gamma,guarded,tune,decision=calibration(out,year,data['X_B'],rows,role,cap,base,edges,meta)
    all_curves=np.stack([base[0],base[1],(1-gamma)*base[0]+gamma*base[1],(1-guarded)*base[0]+guarded*base[1]])
    np.savez_compressed(out/f'private/model_{year}.npz',curves=all_curves,edges=edges,methods=CFG['methods'],gamma=gamma,gamma_deployed=guarded)
    fitX=data['X_B'][role=='train'];verify(out,year,forests,fitX,all_curves,edges,meta,gamma,guarded)
    evaluate(v,out,year,all_curves,edges,meta)
    # Aggregate diagnostics copied from the private ER fit; never copy models/records.
    for name in ['reliability.csv','ER_diagnostics.csv','training_support_summary.csv']:
        import shutil
        shutil.copyfile(internal/'results'/name,out/'results'/name)
    js(out/'audit/full_entrypoint.json',dict(status='passed',year=year,seconds=time.time()-started,
       forests_retrained=3,outer_tree_count=96,gamma_tuned=gamma,gamma_deployed=guarded,
       original_products_never_written=True,no_refitting_after_certification=True,
       calibration_sample_noninferiority=tune['improvement']>=-1e-10))
    print('YEAR_COMPLETE',year,'gamma',gamma,'deployed',guarded,'seconds',time.time()-started,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    f=sub.add_parser('fit');f.add_argument('--v1-root',required=True,type=Path);f.add_argument('--output',required=True,type=Path);f.add_argument('--year',required=True,type=int,choices=CFG['years'])
    t=sub.add_parser('selftest');t.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    if a.cmd=='fit':run(a.v1_root,a.output,a.year)
    else:
        from safe_selftest import run as test
        test(a.output)
