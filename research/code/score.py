"""Native hybrid-curve IBS with common maturity and company-level aggregation."""
from core import *
import sys,time
from numpy.polynomial.legendre import leggauss
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vendor'))
from frozen_scoring import losses,primitive

def native_integrals(model,method,W,stops,q,phases=None):
    n=W.shape[0];z,w=leggauss(q);I=np.zeros((n,len(stops),3));I2=np.zeros_like(I)
    if str(model.get('season_phase',''))=='doy':
        # Day-of-year seasonal models: landmark phase outer, blocks of intervals inner (same quadrature).
        for m in np.unique(phases):
            idx=np.flatnonzero(phases==m);Wm=W[idx];used=np.unique(Wm.indices);sub=submodel(model,used);Wm=Wm[:,used]
            for start in range(0,len(stops)-1,256):
                end=min(start+256,len(stops)-1);a=stops[start:end];b=stops[start+1:end+1]
                x=((a+b)[:,None]/2+(b-a)[:,None]/2*z).ravel();leaf=leaf_predict(sub,method,x,int(m))
                p=(Wm@leaf.reshape(len(leaf),-1)).reshape(len(idx),end-start,q,3)
                val=np.einsum('nbqk,q,b->nbk',p,w,(b-a)/2);val2=np.einsum('nbqk,nbqk,q,b->nbk',p,p,w,(b-a)/2)
                I[idx,start+1:end+1]=I[idx,start,None]+np.cumsum(val,axis=1);I2[idx,start+1:end+1]=I2[idx,start,None]+np.cumsum(val2,axis=1)
        return I,I2
    for start in range(0,len(stops)-1,24):
        end=min(start+24,len(stops)-1);a=stops[start:end];b=stops[start+1:end+1]
        x=((a+b)[:,None]/2+(b-a)[:,None]/2*z).ravel()
        p=row_predict(model,method,W,x,phases).reshape(n,end-start,q,3)
        val=np.einsum('nbqk,q,b->nbk',p,w,(b-a)/2)
        val2=np.einsum('nbqk,nbqk,q,b->nbk',p,p,w,(b-a)/2)
        I[:,start+1:end+1]=I[:,start,None]+np.cumsum(val,axis=1)
        I2[:,start+1:end+1]=I2[:,start,None]+np.cumsum(val2,axis=1)
    return I,I2

def run(out,year,method):
    out=Path(out);v=out/'private/input_v1';cfg=json.loads((out/'config/protocol.json').read_text())
    d=pd.read_parquet(v/f'baseline/data/{year}_test_rows.parquet')
    rt=loadnp(out/f'private/routes_{year}.npz');assert np.array_equal(d.row_id,rt['row_ids']) and np.array_equal(d.code,rt['company_ids'])
    model=loadnp(out/f'private/model_{year}.npz');W=routing_matrix(rt['routes'],len(model['tau']))
    phases=season_phase(model,d.landmark)  # seasonal models: landmark month (step 2) or day of year (step 3)
    tm=d.annual_time.to_numpy(float);event=d.annual_event.to_numpy(int);obs=pd.to_datetime(d.landmark)+pd.Timedelta(hours=15)
    end=pd.to_datetime(d.administrative_cutoff)+pd.Timedelta(hours=23,minutes=59,seconds=59)
    hs={m:((pd.to_datetime(d.landmark)+pd.DateOffset(months=m))-pd.to_datetime(d.landmark)).dt.days.to_numpy(float) for m in cfg['months']}
    eligible={m:(obs+pd.to_timedelta(h,unit='D')<=end).to_numpy() for m,h in hs.items()}
    for m,h in hs.items():assert not np.any(eligible[m]&(event==0)&(tm<h)),'Nonadministrative censoring: IPCW adaptation required'
    checks={};maxerr=0.;scores={};predictions={}
    if method in METHODS:
        maxh=max(h.max() for h in hs.values());stops=np.unique(np.r_[0,model['edges'][model['edges']<maxh],model['tau'][model['tau']<maxh],tm[(event>0)&(tm<maxh)],*[np.unique(h) for h in hs.values()],maxh])
        I,I2=native_integrals(model,method,W,stops,8,phases)
        uniqueh=np.unique(np.concatenate(list(hs.values())))
        ph=row_predict(model,method,W,uniqueh,phases)
        def at(t):
            ix=np.searchsorted(stops,t);assert np.allclose(stops[ix],t,rtol=0,atol=1e-10)
            # loss() requests predictions only at h; event-time values are unused.
            hix=np.minimum(np.searchsorted(uniqueh,t),len(uniqueh)-1)
            return ph[np.arange(len(d)),hix],I[np.arange(len(d)),ix],I2[np.arange(len(d)),ix]
        for m,h in hs.items():scores[m]=losses(at,h,tm,event)
        # Repeat native integration at predefined double precision quadrature order.
        Ihi,I2hi=native_integrals(model,method,W,stops,16,phases)
        maxerr=max(float(abs(Ihi-I).max()),float(abs(I2hi-I2).max()))
        delta_score=0.
        for m,h in hs.items():
            ix=np.searchsorted(stops,h);upto=np.where(event>0,np.minimum(tm,h),h);it=np.searchsorted(stops,upto);rows=np.arange(len(d))
            dd=I2hi[rows,ix]-I2[rows,ix];dd[:,0]-=2*(Ihi[rows,it,0]-I[rows,it,0])
            for k in [1,2]:dd[:,k]-=2*((Ihi[rows,ix,k]-I[rows,ix,k])-(Ihi[rows,it,k]-I[rows,it,k]))*(event==k)
            delta_score=max(delta_score,float(abs(dd/h[:,None]).max()))
        assert delta_score<1e-8,(year,method,delta_score)
        checks.update(integration_breaks=len(stops),quadrature_order=8,check_order=16,max_integral_difference=maxerr,max_IBS_difference=delta_score)
        fullgrid=np.unique(np.r_[0.,model['edges']]);full=row_predict(model,method,W,fullgrid,phases)
        np.savez_compressed(out/f'private/predictions_{year}_{method}.npz',grid=fullgrid,states=full,row_ids=rt['row_ids'],company_ids=rt['company_ids'],native_model=f'model_{year}.npz',native_routes=f'routes_{year}.npz',interpolation='use code/core.py leaf_predict; sampled states are not a step curve',**({} if phases is None else {'landmark_phase':phases}))
    else:
        old='Evidence' if method=='V1_Evidence' else method
        pack=loadnp(v/f'predictions/{year}_{old}.npz');assert np.array_equal(pack['routes'],rt['routes'])
        p=(W@pack['leaf_point'].reshape(len(model['tau']),-1)).reshape(len(d),len(pack['grid']),3)
        at=primitive(p[:,:,1:],pack['grid'])
        for m,h in hs.items():scores[m]=losses(at,h,tm,event)
        checks['integration']='frozen exact step primitive'
    weeks=[];summary=[];curves=[];cov=[];coverage_arrays={}
    fallback=W@model['fallback'].astype(float)
    for m,h in hs.items():
        mask=eligible[m];vals=scores[m]
        # Calendar h varies by company week. Compute coverage at unique horizons.
        tail=np.zeros(len(d))
        for t in np.unique(h):
            ii=h==t;tail[ii]=(W@((t>model['tau'])&~model['fallback']).astype(float))[ii]
        coverage_arrays[f'tail_at_{m}m']=tail
        frame=d.loc[mask,['row_id','code','landmark']].copy();frame['year']=year;frame['months']=m;frame['method']=method
        frame['h_days']=h[mask];frame['fallback_weight']=fallback[mask];frame['tail_weight']=tail[mask]
        for metric,arr in zip(['IBS','Brier','prediction','observed'],vals):
            for k,state in enumerate(STATES):frame[f'{metric}_{state}']=arr[mask,k]
        weeks.append(frame)
        for population,mm in [('all_routes',np.ones(len(d),bool)),('mature',mask)]:
            f=pd.DataFrame({'code':d.code[mm],'fallback':fallback[mm],'tail':tail[mm]})
            g=f.groupby('code').mean(numeric_only=True)
            cov.append(dict(year=year,months=m,population=population,companies=len(g),weeks=int(mm.sum()),fallback_weight=float(g.fallback.mean()) if len(g) else np.nan,tail_weight=float(g['tail'].mean()) if len(g) else np.nan))
        for measure in ['IBS','Brier','prediction','observed']:
            for state in STATES:
                col=f'{measure}_{state}';g=frame.groupby('code')[col].mean()
                summary.append(dict(year=year,months=m,window=f'0_{m}',method=method,metric=measure,state=state,value=float(g.mean()) if len(g) else np.nan,companies=len(g),weeks=int(mask.sum())))
    for lo,hi in [(6,12),(12,18),(18,24)]:
        mask=eligible[hi];val=(scores[hi][0]*hs[hi][:,None]-scores[lo][0]*hs[lo][:,None])/(hs[hi]-hs[lo])[:,None]
        for k,state in enumerate(STATES):
            cc=pd.Series(val[mask,k],index=d.code[mask]).groupby(level=0).mean()
            summary.append(dict(year=year,months=hi,window=f'{lo}_{hi}',method=method,metric='IBS',state=state,value=float(cc.mean()) if len(cc) else np.nan,companies=len(cc),weeks=int(mask.sum())))
    # Curves on the fixed 18-calendar-month mature set, plot time as fraction of each row's natural horizon.
    mask=eligible[18];h=hs[18];ii=np.flatnonzero(mask);codes=d.code.to_numpy()[mask]
    doy_model=method in METHODS and str(model.get('season_phase',''))=='doy'
    if doy_model:allt=np.unique(np.concatenate([f*h for f in np.linspace(0,1,37)]));ppall=row_predict(model,method,W,allt,phases)  # one pass over phases
    for fraction in np.linspace(0,1,37):
        tt=fraction*h;unique=np.unique(tt)
        if doy_model:pp=ppall[:,np.searchsorted(allt,unique)]
        elif method in METHODS:pp=row_predict(model,method,W,unique,phases)
        else:leaf=step(pack['leaf_point'],pack['grid'],unique);pp=(W@leaf.reshape(len(leaf),-1)).reshape(len(d),len(unique),3)
        pp=pp[np.arange(len(d)),np.searchsorted(unique,tt)]
        yy=np.eye(3)[np.where((event>0)&(tm<=tt),event,0)]
        for k,s in enumerate(STATES[:3]):
            pm=pd.Series(pp[mask,k],index=codes).groupby(level=0).mean();om=pd.Series(yy[mask,k],index=codes).groupby(level=0).mean()
            curves.append(dict(year=year,method=method,fraction_of_18_calendar_months=fraction,nominal_month_position=18*fraction,state=s,predicted=float(pm.mean()) if len(pm) else np.nan,observed=float(om.mean()) if len(om) else np.nan,companies=len(pm),weeks=len(ii)))
    pd.concat(weeks,ignore_index=True).to_parquet(out/f'private/scores_{year}_{method}.parquet',index=False)
    csv(out/f'results/score_{year}_{method}.csv',summary);csv(out/f'results/curves_{year}_{method}.csv',curves)
    if method=='Recent':
        csv(out/f'results/coverage_{year}.csv',cov)
        np.savez_compressed(out/f'private/coverage_{year}.npz',row_ids=rt['row_ids'],fallback_weight=fallback,**coverage_arrays)
    checks.update(status='passed',year=year,method=method,all_evaluation_weeks=len(d),mature={str(m):int(eligible[m].sum()) for m in hs})
    savejson(out/f'audit/score_{year}_{method}.json',checks);print('SCORED',year,method,checks,flush=True)

if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]),sys.argv[3])
