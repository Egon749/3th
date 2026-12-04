"""Separate read-only empirical audit. No reuse of fitted A/B to recompute optimum."""
import argparse,json,sys
from pathlib import Path
import numpy as np,pandas as pd
from run import CFG,js,load,digest,assignments
from weighted_forest import weighted_cuts,schedules,ForestConfig


def direct_loss(P,edges,h,time,event):
    result=[]
    for i in range(len(P)):
        cuts=np.unique(np.r_[0,h[i],edges[edges<h[i]],time[i] if 0<time[i]<h[i] else h[i]])
        mids=(cuts[:-1]+cuts[1:])/2;ix=np.searchsorted(edges,mids,side='right')-1
        p=P[i,np.maximum(ix,0)].copy();p[ix<0]=[1.,0.,0.]
        truth=np.eye(3)[np.where((event[i]>0)&(mids>=time[i]),event[i],0).astype(int)]
        result.append(float(np.sum(np.diff(cuts)*np.sum((p-truth)**2,axis=1))/h[i]))
    return np.asarray(result)


def direct_A(P0,P1,edges,h):
    result=[]
    for i in range(len(P0)):
        cuts=np.r_[0,edges[edges<h[i]],h[i]];mids=(cuts[:-1]+cuts[1:])/2;ix=np.searchsorted(edges,mids,side='right')-1
        delta=P1[i,np.maximum(ix,0)]-P0[i,np.maximum(ix,0)];delta[ix<0]=0
        result.append(float(np.diff(cuts)@np.sum(delta*delta,axis=1)/h[i]))
    return np.asarray(result)


def run(root,v):
    results=[];maxloss=0.;maxmix=0.;maxprob=0.;maxgamma=0.
    for y in CFG['years']:
        out=root/f'year_{y}';ad=out/'private/training_input'
        df=pd.read_parquet(v/f'baseline/data/{y}_train_rows.parquet',columns=['row_id','code','entry_year'])
        orig=load(v/f'baseline/data/{y}_train.npz');roles=assignments(df,y)
        recorded=pd.read_csv(out/'private/company_roles.csv',dtype={'code':str})
        pd.testing.assert_frame_equal(roles.reset_index(drop=True),recorded,check_dtype=False)
        rm=df.code.map(roles.set_index('code').role);fit=rm.eq('train').to_numpy()
        train=load(ad/f'baseline/data/{y}_train.npz')
        assert all(np.array_equal(train[k],orig[k][fit],equal_nan=True) if train[k].dtype.kind=='f' else np.array_equal(train[k],orig[k][fit]) for k in train)
        kept=set(df.loc[fit,'code']);excluded=set(df.loc[~fit,'code']);assert kept.isdisjoint(excluded)
        source_cfg=json.loads((v/'config.json').read_text())
        for seed in CFG['seeds']:
            m=load(ad/f'baseline/models/{y}_B_{seed}.npz');meta=json.loads(str(m['metadata']))
            cfg=ForestConfig(**dict(source_cfg['forest_config'],seed=seed))
            assert set(m['company_ids'])==kept
            cuts=weighted_cuts(train['X_B'],train['weight'],cfg.n_thresholds,source_cfg['extra_fixed_cuts'])
            assert all(np.array_equal(a,b) for a,b in zip(cuts,meta['shared_cuts']))
            assert np.array_equal(m['candidate_slots'],schedules(train['X_B'].shape[1],cfg))
            for ti in range(32):
                rng=np.random.default_rng(np.random.SeedSequence([seed,ti,0]));counts=np.bincount(rng.integers(len(kept),size=len(kept)),minlength=len(kept))
                assert np.array_equal(counts,m['bootstrap_counts'][ti])
        model=load(out/f'private/model_{y}.npz');g=float(model['gamma']);gd=float(model['gamma_deployed']);C=model['curves']
        assert np.array_equal(C[2],(1-g)*C[0]+g*C[1]);assert np.array_equal(C[3],(1-gd)*C[0]+gd*C[1])
        for phase in ['tune','certify']:
            z=load(out/f'private/{phase}_predictions.npz');assert set(z['codes'])==set(roles.loc[roles.role.eq(phase),'code'])
            l0=direct_loss(z['P0'],z['edges'],z['horizon'],z['time'],z['event'])
            l1=direct_loss(z['P1'],z['edges'],z['horizon'],z['time'],z['event'])
            a=direct_A(z['P0'],z['P1'],z['edges'],z['horizon']);b=(l1-l0-a)/2
            f=pd.DataFrame(dict(code=z['codes'],L0=l0,A=a,B=b)).groupby('code').mean()
            rec=pd.read_parquet(out/f'private/{phase}_company_coefficients.parquet').loc[f.index]
            error=float(abs(f[['L0','A','B']].to_numpy()-rec[['L0','A','B']].to_numpy()).max());maxloss=max(maxloss,error);assert error<1e-10
            if phase=='tune':
                G=float(np.clip(-f.B.mean()/f.A.mean(),0,1)) if f.A.mean()>0 else 0.
                maxgamma=max(maxgamma,abs(G-g));assert abs(G-g)<1e-10
                baseline=f.L0.mean();tuned=baseline+2*g*f.B.mean()+g*g*f.A.mean();assert tuned<=baseline+1e-10
            else:
                d=(2*g*f.B+g*g*f.A)/2
                bound=0. if g==0 else float(d.mean()+np.sqrt(2*np.log(1/CFG['certification']['annual_alpha'])/len(d)))
                rr=json.loads((out/'audit/certification.json').read_text());assert abs(bound-rr['upper_bound_normalized'])<1e-10
                expected=g if g==0 or bound<=0 else 0.;assert gd==expected
        predictions=[]
        for method in CFG['methods']:
            z=load(out/f'private/predictions_{y}_{method}.npz');P=z['states'];predictions.append(P)
            maxprob=max(maxprob,float(abs(P.sum(2)-1).max()))
            assert P.min()>-1e-12 and np.diff(P[:,:,1:],axis=1).min()>-1e-12 and abs(P.sum(2)-1).max()<1e-12
        maxmix=max(maxmix,float(abs(predictions[2]-((1-g)*predictions[0]+g*predictions[1])).max()))
        assert maxmix<1e-12
        if gd==0:assert np.array_equal(predictions[3],predictions[0])
        decision=json.loads((out/'audit/certification.json').read_text());evaluation=json.loads((out/'audit/score_check.json').read_text())
        assert decision['locked_at_utc']<=evaluation['evaluation_started_at_utc']
        results.append(dict(year=y,train_companies=len(kept),tune_companies=int(roles.role.eq('tune').sum()),certify_companies=int(roles.role.eq('certify').sum()),
            cuts_and_bootstrap_training_only=True,original_training_rows_exact_subset=True,gamma_independently_recomputed=True,gate_independently_recomputed=True,
            decision_locked_before_test_loading=True))
    code=json.loads((root/'audit/code_before_fit.json').read_text())
    repo=Path(__file__).resolve().parents[2]
    assert all(digest(repo/f['path'])==f['sha256'] for f in code['files']), 'Fitting code changed after freeze'
    js(root/'audit/independent_audit.json',dict(status='passed',years=results,max_independent_integral_error=maxloss,
        max_gamma_error=maxgamma,max_forest_mixture_error=maxmix,max_full_probability_sum_error=maxprob,
        code_frozen_during_training=True,statistical_iid_and_distributional_assumptions_not_empirically_proven=True))
    print('INDEPENDENT AUDIT PASSED',maxloss,maxgamma,maxmix,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',required=True,type=Path);p.add_argument('--v1-root',required=True,type=Path);a=p.parse_args();run(a.run,a.v1_root)
