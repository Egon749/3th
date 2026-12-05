"""Read frozen forests/caches; fit only registered leaf-curve combination scalars."""
from pathlib import Path
import sys,json,time,argparse,hashlib
from copy import deepcopy
from types import SimpleNamespace
from datetime import datetime,timezone
import numpy as np,pandas as pd
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'er_curve'))
from common import load,js,csv,digest,groups,hashed,forest_predict,WeightedForest,CIFExpansion,TRAIN_COLS,CFG as OLD,STATES
from run import inputs,route_forests,fload
from network import curve_stats
from evidence import consonant,combine,readout,BITS
from audit import local_artifact,direct_loss,direct_forest
from decompose_loss import terms
from mixture import score_curves,coefficients
sys.path.insert(0,str(HERE))
from math_core import coherent,recovery_target,mix,scalar_fit,simplex_fit,qvalue
CFG=json.loads((HERE/'protocol.json').read_text())
METHODS=CFG['primary_methods']+CFG['secondary_methods']

def stamp():return datetime.now(timezone.utc).isoformat()
def average_rows(a,codes):
    f=pd.DataFrame(a);f['code']=np.asarray(codes,str)
    return f.groupby('code',sort=True).mean()
def stats(P0,P1,edges,h,t,j,codes):
    L,A,C=coefficients(P0,P1,edges,h,t,j)
    return [average_rows(z,codes).mean().to_numpy() for z in (L,A,C)]
def gram(pred,edges,h,t,j,codes):
    base=pred[0];L=[];A=[];b=[]
    for P in pred[1:]:
        l,a,c=stats(base,P,edges,h,t,j,codes);L.append(l);A.append(a);b.append(c)
    A=np.array(A).T;b=np.array(b).T;G=np.zeros((4,3,3))
    for i in range(3):G[:,i,i]=A[:,i]
    for i in range(3):
        for k in range(i+1,3):
            _,a,_=stats(base,(pred[i+1]+pred[k+1])/2,edges,h,t,j,codes)
            G[:,i,k]=G[:,k,i]=2*a-(A[:,i]+A[:,k])/2
    assert min(np.linalg.eigvalsh(g).min() for g in G)>-1e-10
    return np.array(L).mean(0),b,G

def effective_support(source,rows,cap,ctx,net,sel,forests):
    roles=local_artifact(ctx/'private/roles.npz');mask=rows.row_id.isin(roles['training_row_ids']).to_numpy()
    assert np.array_equal(rows.loc[mask,'row_id'],roles['training_row_ids'])
    d={k:v[mask] for k,v in source.items()};dr=rows.loc[mask];ca=cap[mask]
    codes,ci=np.unique(d['groups'],return_inverse=True);recent=dr.entry_year.to_numpy()>=int(ctx.name[:4])-3
    panels=hashed(d['groups'],OLD['shared_panel_key'],2);idx=int(sel['CURVE'].split('_')[1]);par=OLD['parameters'][idx]
    leaves=pd.read_csv(ctx/'private/leaves.csv');diag=pd.read_parquet(ctx/'private/evidence_diagnostics.parquet');diag=diag[diag.param.eq(idx)].set_index('leaf')
    output=[];offset=0;reconstruction=0.
    for seed,f in zip(OLD['seeds'],forests):
        routes,_,loc=f.leaf_encoding(d['X_B']);assert np.array_equal(f.company_ids_,codes)
        for li,(ti,ni) in enumerate(loc):
            g=offset+li;row=leaves.iloc[g];saved=diag.loc[g]
            assert (int(row.seed),int(row.tree),int(row.node))==(seed,ti,ni)
            av=np.array([True,row.recent_companies>0,row.old_companies>0,True]);theta=int(BITS[av].sum())
            if par['r']>0:
                oob=f.bootstrap_counts_[ti,ci]==0
                L,N=curve_stats(net['basis'][g],routes[:,ti]==li,oob,recent,panels,ci,d['time'],d['event'],ca,net['edges'],len(codes))
                assert np.array_equal(N,[saved.panel0_companies,saved.panel1_companies])
                beta=[consonant(L[e],int(N[e]),av,par['tau']) for e in range(2)]
                active=np.array([not(len(z)==1 and z.get(theta)==1.) for z in beta])
                m,K,R,count=combine(beta,[par['r']]*2,av);alpha=readout(m,av,True)
                err=float(abs(alpha-saved[['P_weight','N_weight','O_weight','A_weight']].to_numpy(float)).max())
                reconstruction=max(reconstruction,err);assert err<1e-12 and count==saved.active_modules
            else:
                N=np.array([saved.panel0_companies,saved.panel1_companies],int);active=np.zeros(2,bool)
                assert saved.active_modules==0
            n=int(N[active].sum());assert int(active.sum())==saved.active_modules
            output.append(dict(leaf=g,seed=seed,tree=ti,node=ni,n_effective=n,s=n/(n+CFG['shrinkage_c']),active_modules=int(active.sum()),panel0_companies=int(N[0]),panel1_companies=int(N[1]),panel0_active=bool(active[0]),panel1_active=bool(active[1])))
        offset+=len(loc)
    assert offset==len(net['basis'])
    return pd.DataFrame(output),reconstruction

def context(source,rows,cap,prev,out,y,fold,sel):
    ctx=prev/f'contexts/{y}_{"full" if fold<0 else "fold"+str(fold)}';z=load(ctx/'private/network.npz');forests=fload(ctx)
    support,err=effective_support(source,rows,cap,ctx,z,sel,forests)
    support.to_parquet(out/f'private/support_{fold}.parquet',index=False)
    mi={m:i for i,m in enumerate(z['methods'])}
    D=dict(B=z['basis'],P=z['curves'][mi['Pooled_AJ']],L=z['curves'][mi[sel['LINEAR']]],E=z['curves'][mi[sel['CURVE']]],edges=z['edges'],support=support,forests=forests,fold=fold,evidence_error=err)
    if fold>=0:
        routes=local_artifact(ctx/'private/validation_routes.npz');ix=pd.Series(np.arange(len(rows)),index=rows.row_id).loc[routes['row_ids']].to_numpy()
        D.update(routes=routes['routes'],ix=ix,h=np.minimum(cap[ix],D['edges'][-1]),t=source['time'][ix],j=source['event'][ix],codes=source['groups'][ix])
        assert set(D['codes']).isdisjoint(set(local_artifact(ctx/'private/roles.npz')['training_companies']))
        saved=pd.read_parquet(ctx/'private/oof_company_scores.parquet')
        for name,c in [('Pooled_AJ',D['P']),(sel['LINEAR'],D['L']),(sel['CURVE'],D['E'])]:
            P=forest_predict(c,D['routes']);val=score_curves(P,D['edges'],D['h'],D['t'],D['j'])[0]
            means=average_rows(val,D['codes']);old=saved[saved.method.eq(name)].set_index('code').loc[means.index]
            assert abs(means[3]-old.full).max()<1e-10
    print('FROZEN_CONTEXT',y,fold,'support_reconstruction_error',err,flush=True)
    return D

def scalar_direction(B,T,D,constrained,out,label):
    p0=forest_predict(B,D['routes']);p1=forest_predict(T,D['routes'])
    L,A,C=stats(p0,p1,D['edges'],D['h'],D['t'],D['j'],D['codes'])
    lam,record=scalar_fit(A,C,constrained)
    direct=average_rows(score_curves(mix(p0,p1,lam),D['edges'],D['h'],D['t'],D['j'])[0],D['codes']).mean().to_numpy()
    error=float(abs(direct-(L+np.array(record['delta']))).max());assert error<1e-10
    record.update(branch=label,baseline_loss=L.tolist(),fitted_loss=direct.tolist(),companies=len(np.unique(D['codes'])),weeks=len(D['codes']),direct_error=error)
    return lam,record

def structure(out,y,forests,X,curves,edges):
    trees=[];li=0
    for f in forests:
        assert f.audit()['max_path_variables']<=2
        for tree in f.trees_:
            nt=deepcopy(tree)
            for node in nt:
                if 'cif' in node:node['cif']=curves[0,li];li+=1
            trees.append(nt)
    assert len(trees)==96 and li==curves.shape[1]
    fake=SimpleNamespace(trees_=trees,grid_=edges,n_features_=X.shape[1],audit=lambda:{'max_path_variables':2})
    template=CIFExpansion.from_forest(fake,X)
    probe=X[np.unique(np.linspace(0,len(X)-1,64,dtype=int))];probe=np.r_[probe,np.full((1,X.shape[1]),np.nan)]
    routes=route_forests(forests,probe);records=[]
    for name,C in zip(METHODS,curves):
        coherent(C);ex=deepcopy(template);ex.coefficients=C/96;ex.mu=np.einsum('i,itk->tk',ex.mass.prod(1),ex.coefficients);ex._index()
        actual=direct_forest(C,routes);model=ex.predict(probe);rec=np.broadcast_to(ex.mu,(len(probe),*ex.mu.shape)).copy()
        for k in ex.mains:rec+=ex.component(probe,(k,))
        for pair in ex.pairs:rec+=ex.component(probe,pair)
        err=float(abs(actual-model).max());cerr=float(abs(rec-model).max());assert max(err,cerr)<1e-10
        ex.save(out/f'private/expansion_{name}.npz')
        records.append(dict(year=y,method=name,q_max=int((ex.features>=0).sum(1).max()),reconstruction_error=err,component_error=cerr,probability_error=float(abs(C.sum(-1)-1).max()),support_days=edges[-1]))
    csv(out/'results/structural_verification.csv',records)
    return records

def evaluate(v,prev,out,y,curves,edges,forests,traincodes,support):
    assert (out/'audit/fit_locked.json').exists()
    d=pd.read_parquet(v/f'baseline/data/{y}_test_rows.parquet',columns=['row_id','code','landmark','annual_time','annual_event','administrative_cutoff'])
    X=load(v/f'baseline/data/{y}_test.npz')['X_B'];routes=local_artifact(prev/f'year_{y}/private/test_routes.npz');assert np.array_equal(routes['row_ids'],d.row_id)
    routes=routes['routes'];assert np.array_equal(routes,route_forests(forests,X)) and set(d.code).isdisjoint(traincodes)
    old=local_artifact(prev/f'year_{y}/private/predictions_{y}_Pooled_AJ.npz');old_scores=pd.read_parquet(prev/f'year_{y}/private/scores_{y}_Pooled_AJ.parquet')
    obs=pd.to_datetime(d.landmark)+pd.Timedelta(hours=15);end=pd.to_datetime(d.administrative_cutoff)+pd.Timedelta(hours=23,minutes=59,seconds=59)
    cap=(end-obs).dt.total_seconds().to_numpy()/86400;t=d.annual_time.to_numpy();j=d.annual_event.to_numpy();summ=[];maturity=[];maxscore=0.;maxroute=0.
    np.savez_compressed(out/'private/test_routes.npz',routes=routes,row_ids=d.row_id.to_numpy(str))
    for mi,(method,C) in enumerate(zip(METHODS,curves)):
        P=forest_predict(C,routes);coherent(P)
        if mi==0:assert np.array_equal(P,old['states']);P0=P.copy()
        if mi<4:assert np.array_equal(P[:,:,1],P0[:,:,1])
        np.savez_compressed(out/f'private/predictions_{y}_{method}.npz',edges=edges,states=P,row_ids=d.row_id.to_numpy(str))
        frames=[]
        for mo in [0,6,12,18,24]:
            if mo==0:h=np.minimum(cap,edges[-1]);mask=h>0
            else:
                h=((pd.to_datetime(d.landmark)+pd.DateOffset(months=mo))-pd.to_datetime(d.landmark)).dt.days.to_numpy(float)
                mask=(obs+pd.to_timedelta(h,unit='D')<=end).to_numpy()&(h<=edges[-1])
            assert not np.any(mask&(j==0)&(t<h-1e-8))
            vals=score_curves(P[mask],edges,h[mask],t[mask],j[mask]) if mask.any() else [np.empty((0,4))]*4
            f=d.loc[mask,['row_id','code','landmark']].copy();f['year']=y;f['months']=mo;f['method']=method;f['h_days']=h[mask]
            for metric,z in zip(['IBS','Brier','prediction','observed'],vals):
                for k,s in enumerate(STATES):f[f'{metric}_{s}']=z[:,k]
            if len(f):
                sample=np.unique(np.linspace(0,len(f)-1,29,dtype=int));ix=np.flatnonzero(mask)[sample]
                dl=direct_loss(P[ix],edges,h[ix],t[ix],j[ix]);error=float(abs(dl-vals[0][sample,:3]).max());maxscore=max(maxscore,error);assert error<1e-10
            if mo and mi==0:
                b=old_scores[old_scores.months.eq(mo)];assert np.array_equal(b.row_id,f.row_id)
                if len(b):assert abs(b[[f'IBS_{s}' for s in STATES]].to_numpy()-vals[0]).max()<1e-12
            frames.append(f)
            if mi==0:maturity.append(dict(year=y,months=mo,companies=f.code.nunique(),weeks=len(f),h_min=float(h[mask].min()) if mask.any() else None,h_max=float(h[mask].max()) if mask.any() else None))
        pd.concat(frames).to_parquet(out/f'private/scores_{y}_{method}.parquet',index=False)
        idx=np.unique(np.linspace(0,len(P)-1,43,dtype=int));error=float(abs(direct_forest(C,routes[idx])-P[idx]).max());maxroute=max(maxroute,error);assert error<1e-12
    csv(out/'results/maturity.csv',maturity)
    js(out/'audit/evaluation.json',dict(status='passed',evaluation_started_after_fit_lock=True,retrospective=True,pooled_prediction_bitwise_regression=True,pooled_weekly_score_regression=True,protected_D_bitwise_identity=True,max_score_direct_integral_error=maxscore,max_equal_tree_average_error=maxroute,weeks=len(d),companies=d.code.nunique()))

def year(v,prev,root,y):
    begin=time.time();out=root/f'year_{y}';out.mkdir(exist_ok=False)
    for sub in ['private','audit','results']:(out/sub).mkdir()
    source,rows,cap=inputs(v,y);firm=groups(rows,y);role=rows.code.map(firm.set_index('code').role).to_numpy()
    sel=json.loads((prev/f'year_{y}/audit/selection.json').read_text())['selected'];full=context(source,rows,cap,prev,out,y,-1,sel)
    folds=[context(source,rows,cap,prev,out,y,k,sel) for k in range(5)]
    allcodes=np.concatenate([d['codes'] for d in folds]);assert len(set(allcodes))==int((firm.role.eq('train')&firm.recent).sum())
    assert sum(len(set(d['codes'])) for d in folds)==len(set(allcodes))
    folds_gram=[];nc=[]
    for D in folds:
        pred=[forest_predict(D['B'][:,k],D['routes']) for k in range(4)];g=gram(pred,D['edges'],D['h'],D['t'],D['j'],D['codes']);folds_gram.append(g);nc.append(len(set(D['codes'])))
    L0,b,G=[np.average(np.array([g[k] for g in folds_gram]),axis=0,weights=nc) for k in range(3)]
    w,qr=simplex_fit(L0,b,G);front=[]
    for eta in np.linspace(0,1,11):
        wf,rr=simplex_fit(L0,b,G,objective=[0,eta,1-eta,0]);front.append(dict(year=y,eta=eta,**{f'w_{k}':wf[i] for i,k in enumerate(['P','N','O','A'])},**{f'IBS_{k}':rr['loss'][i] for i,k in enumerate(STATES)}))
    wm,mm=simplex_fit(L0,b,G,maximin=True);js(out/'audit/constrained_fit.json',dict(status='passed',year=y,fit=qr,maximin=mm,OOF_companies=sum(nc),L0=L0.tolist(),b=b.tolist(),G=G.tolist(),empirical_not_independent_validation=True))
    csv(out/'results/attainable_frontier.csv',front)
    # Protected ordinary baseline and two matched incremental branches, fit on tune only.
    tune=role=='tune';D=dict(routes=route_forests(full['forests'],source['X_B'][tune]),edges=full['edges'],h=np.minimum(cap[tune],full['edges'][-1]),t=source['time'][tune],j=source['event'][tune],codes=source['groups'][tune])
    P,L,E=full['P'],full['L'],full['E'];s=full['support'].s.to_numpy();fits=[]
    T,capL=recovery_target(P,L);lam,rec=scalar_direction(P,T,D,(2,),out,'Protected_linear');fits.append(rec);B=mix(P,T,lam)
    curves=[P,B];caps=dict(linear=capL)
    for label,C in [('Protected_ER_increment',E),('Protected_linear_increment',L)]:
        T,c=recovery_target(B,C,s);la,re=scalar_direction(B,T,D,(2,),out,label);fits.append(re);curves.append(mix(B,T,la));caps[label]=c
        assert np.array_equal(mix(B,T,0),B) and np.array_equal(T[s==0],B[s==0])
    # Secondary OOF constraints include both causes; ordinary base is fitted once.
    constrained=np.einsum('c,lchk->lhk',w,full['B']);curves.append(constrained)
    for label,key in [('Constrained_ER_increment','E'),('Constrained_linear_increment','L')]:
        pieces=[]
        for F in folds:
            base=np.einsum('c,lchk->lhk',w,F['B']);target=base+F['support'].s.to_numpy()[:,None,None]*(F[key]-base)
            pieces.append(stats(forest_predict(base,F['routes']),forest_predict(target,F['routes']),F['edges'],F['h'],F['t'],F['j'],F['codes']))
        l,a,c=[np.average(np.array([p[k] for p in pieces]),axis=0,weights=nc) for k in range(3)]
        la,re=scalar_fit(a,c,(1,2));re.update(branch=label,baseline_loss=l.tolist(),fitted_loss=(l+np.array(re['delta'])).tolist(),companies=sum(nc),weeks=len(allcodes));fits.append(re)
        target=constrained+s[:,None,None]*(full[key]-constrained);curves.append(mix(constrained,target,la))
        assert np.array_equal(target[s==0],constrained[s==0])
        assert np.max((l+np.array(re['delta']))[1:3]-L0[1:3])<1e-10
    curves=np.array(curves);coherent(curves)
    for mi in [1,2,3]:assert np.array_equal(curves[mi,:,:,1],P[:,:,1])
    support=full['support'].copy()
    for name,c in caps.items():support['cap_'+name]=c
    support.to_parquet(out/'private/leaf_support_caps.parquet',index=False)
    evidence=[]
    for k,g in support.groupby('active_modules'):
        evidence.append(dict(year=y,active_modules=k,leaves=len(g),fraction=len(g)/len(support),n_mean=g.n_effective.mean(),n_median=g.n_effective.median(),s_mean=g.s.mean(),cap_linear_mean=g.cap_linear.mean(),cap_linear_zero=int(g.cap_linear.eq(0).sum()),cap_linear_restricted=int(g.cap_linear.lt(1-1e-12).sum())))
    csv(out/'results/evidence_support.csv',evidence)
    csv(out/'results/tuning.csv',[dict(year=y,branch=f['branch'],lambda_=f['lambda_'],upper=f['upper'],companies=f['companies'],weeks=f['weeks'],**{f'{prefix}_{state}':f[field][i] for prefix,field in [('A','A'),('C','C'),('baseline','baseline_loss'),('fitted','fitted_loss'),('delta','delta')] for i,state in enumerate(STATES)}) for f in fits])
    js(out/'audit/fit_locked.json',dict(status='passed',locked_at_utc=stamp(),frozen_selected=sel,primary_fit_population='predeployment_tune',secondary_fit_population='predeployment_OOF',fits=fits,weights4=w.tolist(),no_evaluation_labels_opened=True))
    np.savez_compressed(out/'private/model.npz',curves=curves,edges=full['edges'],methods=np.array(METHODS),simplex_weights=w)
    checks=structure(out,y,full['forests'],source['X_B'][role=='train'],curves,full['edges'])
    # Old acceptance companies are a retrospective descriptive appendix only.
    val=role=='certify';vr=route_forests(full['forests'],source['X_B'][val]);vh=np.minimum(cap[val],full['edges'][-1]);records=[]
    for method,C in zip(METHODS,curves):
        loss=score_curves(forest_predict(C,vr),full['edges'],vh,source['time'][val],source['event'][val])[0];z=average_rows(loss,source['groups'][val]);z.columns=STATES;z.to_parquet(out/f'private/old_acceptance_{method}.parquet')
        for k in STATES:records.append(dict(year=y,method=method,state=k,IBS=z[k].mean(),companies=len(z),retrospective=True))
    csv(out/'results/old_acceptance_retrospective.csv',records)
    evaluate(v,prev,out,y,curves,full['edges'],full['forests'],set(rows.code),support)
    js(out/'audit/full_entrypoint.json',dict(status='passed',year=y,seconds=time.time()-begin,forests_trained=0,frozen_forests_loaded=18,primary_D_exact=True,max_evidence_reconstruction_error=max(d['evidence_error'] for d in [full]+folds),max_q2_error=max(max(r['reconstruction_error'],r['component_error']) for r in checks)))
    print('YEAR COMPLETE',y,time.time()-begin,flush=True)

def preserve(root,prev,stage):
    roots=json.loads((prev/'private/preservation_after.json').read_text())['roots'];roots.update(previous_curve_run=str(prev),previous_curve_source=str(prev.parent/'repo/research/er_curve'))
    records=[];cache={}
    for label,r in roots.items():
        assert Path(r).exists()
        for f in sorted(Path(r).rglob('*')):
            if not f.is_file():continue
            key=str(f.resolve())
            if key not in cache:cache[key]=digest(f)
            records.append(dict(root=label,path=str(f.relative_to(r)),bytes=f.stat().st_size,sha256=cache[key]))
    if stage=='after':assert records==json.loads((root/'private/preservation_before.json').read_text())['records'],'Frozen inputs changed'
    js(root/f'private/preservation_{stage}.json',dict(roots=roots,records=records))
    js(root/f'audit/preservation_{stage}.json',dict(status='passed',files=len(records),fingerprint=hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest(),unchanged=stage=='after'))
    print('PRESERVATION',stage,len(records),flush=True)

def initialize(root,prev):
    root.mkdir(parents=True,exist_ok=False)
    for p in ['private','audit','logs']:(root/p).mkdir()
    from selftest import run
    run(root/'audit/selftest.json')
    files=[dict(path=str(p.relative_to(HERE)),sha256=digest(p)) for p in sorted(HERE.rglob('*')) if p.is_file() and '__pycache__' not in str(p)]
    js(root/'audit/code_before_fit.json',dict(frozen_at_utc=stamp(),base_commit=CFG['base_commit'],files=files,protocol=CFG))
    preserve(root,prev,'before')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['initialize','year','preserve-after']);p.add_argument('--run',type=Path,required=True);p.add_argument('--previous',type=Path,required=True);p.add_argument('--v1-root',type=Path);p.add_argument('--year',type=int);a=p.parse_args()
    if a.command=='initialize':initialize(a.run,a.previous)
    elif a.command=='year':year(a.v1_root,a.previous,a.run,a.year)
    else:preserve(a.run,a.previous,'after')
