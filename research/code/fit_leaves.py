from core import *
import sys,time

# Leaf training-sample designs. "first" is the frozen 2026-12-02 design and stays bit-identical.
#   first      : first eligible in-bag landmark per company per leaf, unit company weight
#   all_global : every in-bag landmark week; weight = bootstrap count / n_i, n_i = company's training weeks
#                (matches scoring, which averages weeks within company and then weights companies equally)
#   all_leaf   : every in-bag landmark week; weight = bootstrap count / k_i, k_i = company's weeks in this leaf
#                (sensitivity: each company has total weight = its bootstrap count inside every leaf)
# For the all_* designs each leaf's weighted E and d are multiplied by one common factor so that their
# total weight equals the number of distinct companies in the leaf. Ratios (Recent/Pooled/Fixed) are
# unchanged; the evidence likelihood is kept on the scale of independent companies.
SAMPLINGS=['first','all_global','all_leaf']
# Step 2 variants (require an all_* sampling). Defaults reproduce the earlier runs bit for bit.
#   evidence interval   : per 30-day interval compatibility (frozen rule)
#   evidence leaf       : one compatibility per leaf from all supported intervals (core.leaf_evidence)
#   evidence shift_leaf : old source first rescaled by one recent/old rate ratio per cause, estimated over
#                         all leaves and intervals; Pooled/Fixed borrow the shifted old data too; leaf evidence
#   season calendar     : hazard = leaf rate(h) x global calendar-month factor of the interval (core.seasonal_profile);
#                         all four methods use the seasonal effective exposures; interval evidence
# Step 3 variants:
#   season exact        : half-month calendar profiles with exact day-level exposure and day-of-year landmark
#                         phase (core.exact_profiles); --season-causes picks which causes are seasonal:
#                         both, recovery (D flat), recovery_mix (D = flat + seasonal, weight from the last 3
#                         years' landmarks), typed (needs delisting types: D_other and R seasonal, D_trade flat;
#                         three internal causes, summed back to D for prediction).
#   shift ratios        : one per internal cause; a cause with no events in either source keeps ratio 1.
EVIDENCE=['interval','leaf','shift_leaf'];SEASONS=['none','calendar','exact']

def exposure_k(tt,jj,w,edges,tau,K):
    """exposure() for K internal causes coded 1..K."""
    H=len(edges);E=np.zeros(H);d=np.zeros((H,K));n=np.zeros(H)
    for h,b in enumerate(edges):
        a=b-30;b=min(b,tau)
        if b<=a:continue
        inside=(tt>a)&(tt<=b)
        E[h]=(w*np.maximum(0,np.minimum(tt,b)-a)).sum()
        d[h]=[(w*(inside&(jj==k))).sum() for k in range(1,K+1)]
        n[h]=(w*(tt>a)).sum()
    return E,d,n

def phase_exposure(tt,w,ph,edges,tau):
    """Weighted exposure per interval and landmark phase (H x 12), same truncation at tau as exposure()."""
    left=edges-30;width=np.maximum(0,np.minimum(edges,tau)-left)
    expo=np.clip(np.minimum(tt[:,None],np.minimum(edges,tau)[None,:])-left[None,:],0,width[None,:])*w[:,None]
    out=np.zeros((12,len(edges)));np.add.at(out,ph,expo);return out.T

def exposure(tt,jj,w,edges,tau):
    """Weighted piecewise exposure, cause-specific events and number at start per 30-day interval."""
    H=len(edges);E=np.zeros(H);d=np.zeros((H,2));n=np.zeros(H)
    for h,b in enumerate(edges):
        a=b-30;b=min(b,tau)
        if b<=a:continue
        inside=(tt>a)&(tt<=b)
        E[h]=(w*np.maximum(0,np.minimum(tt,b)-a)).sum()
        d[h]=[(w*(inside&(jj==k))).sum() for k in [1,2]]
        n[h]=(w*(tt>a)).sum()
    return E,d,n

def run(out,year):
    out=Path(out);v=out/'private/input_v1';cfg=json.loads((out/'config/protocol.json').read_text());r=cfg['rho'][str(year)]
    sampling=cfg.get('sampling','first');assert sampling in SAMPLINGS,sampling
    evidence=cfg.get('evidence','interval');season=cfg.get('season','none');assert evidence in EVIDENCE and season in SEASONS
    causes_mode=cfg.get('season_causes','both');assert causes_mode in SEASON_CAUSES and (season=='exact' or causes_mode=='both')
    typed=causes_mode=='typed';K=3 if typed else 2
    variant=evidence!='interval' or season!='none';assert not (variant and sampling=='first'),'step 2 variants need all_* sampling'
    rows=pd.read_parquet(v/f'baseline/data/{year}_train_rows.parquet',columns=['row_id','code','entry_year','observed_at','annual_event','annual_time','label_cutoff'])
    X=loadnp(v/f'baseline/data/{year}_train.npz')['X_B'];Xt=loadnp(v/f'baseline/data/{year}_test.npz')['X_B']
    pred=loadnp(v/f'predictions/{year}_B-grid.npz');edges=pred['grid'];H=len(edges);N=len(pred['leaf_point'])
    assert set(rows.label_cutoff)=={f'{year}-01-01T00:00:00'} and (rows.annual_time>0).all()
    cap=(pd.Timestamp(f'{year}-01-01',tz='Asia/Shanghai')-pd.to_datetime(rows.observed_at)).dt.total_seconds().to_numpy()/86400
    assert np.all(rows.annual_time.to_numpy()<=cap+1e-8)
    assert np.all(rows.annual_time[rows.annual_event>0].to_numpy()<cap[rows.annual_event>0])
    weeks_per_company=rows.groupby('code').size()
    rates=np.zeros((4,N,H,K));tau=np.zeros(N);fallback=np.zeros(N,bool);reason=np.zeros(N,np.int8)
    count=int if sampling=='first' else float
    E=np.zeros((N,H,2));d=np.zeros((N,H,2,K),count);nstart=np.zeros((N,H,2),count);scale=np.ones(N)
    aa=np.full((N,H),np.nan);cohorts=[];checks=[];ident=[];solver=[];offset=0;route_parts=[];train_parts=[]
    # Internal cause code per training week: 1 D (D_other if typed), 2 R, 3 D_trade.
    cause_rows=rows.annual_event.to_numpy().astype(int).copy();type_counts={}
    if typed:
        types=pd.read_csv(out/'private/delisting_types.csv',dtype=str);assert types.code.is_unique
        kind=rows.code.map(dict(zip(types.code,types.delisting_type.str.strip().str.lower())))
        trade=(cause_rows==1)&(kind=='trading').to_numpy();cause_rows[trade]=3
        delisted=rows.code[cause_rows%2==1].unique();known=set(types.code)
        type_counts=dict(delisted_training_companies=int(len(delisted)),trading=int(rows.code[cause_rows==3].nunique()),other=int(rows.code[cause_rows==1].nunique()),missing_type_counted_as_other=int(sum(c not in known for c in delisted)))
    if season=='exact':
        doy_rows=landmark_doy(rows.observed_at);obs=pd.to_datetime(rows.observed_at)
        window=((obs>=pd.Timestamp(f'{year-3}-01-01',tz='Asia/Shanghai'))&(obs<pd.Timestamp(f'{year}-01-01',tz='Asia/Shanghai'))).to_numpy()
        profiles,season_info=exact_profiles(rows.annual_time.to_numpy(),cause_rows,1/rows.code.map(weeks_per_company).to_numpy(float),doy_rows,edges,causes_mode,window)
        Qcal,Vcal=calendar_integrals(profiles,int(edges[-1]));g_season=season_table(Qcal,edges);Ek_exact=np.zeros((N,H,2,K))
    if season=='calendar':
        phase_rows=landmark_phase(rows.observed_at)
        g_season,s_profile,alpha=seasonal_profile(rows.annual_time.to_numpy(),rows.annual_event.to_numpy(),1/rows.code.map(weeks_per_company).to_numpy(float),phase_rows,edges)
        Ephase=np.zeros((N,H,2,12))
    for seed in cfg['seeds']:
        cache=loadnp(v/f'cache/{year}_final_seed{seed}.npz');model=loadnp(v/f'baseline/models/{year}_B_{seed}.npz');meta=json.loads(str(model['metadata']))
        assert np.array_equal(rows.row_id,cache['row_ids']) and np.array_equal(rows.annual_time,cache['time']) and np.array_equal(rows.annual_event,cache['event'])
        assert np.array_equal(model['bootstrap_counts'],cache['bootstrap_counts'])
        assert np.array_equal(model['company_ids'][cache['company_index']],rows.code)
        train_route=route_metadata(X,meta,cache['locations']);assert np.array_equal(train_route,cache['train_routes'])
        route=route_metadata(Xt,meta,cache['locations'],offset);route_parts.append(route);train_parts.append(train_route+offset)
        for li,(tree,node) in enumerate(cache['locations']):
            g=offset+li;counts=cache['bootstrap_counts'][tree,cache['company_index']];keep=(cache['train_routes'][:,tree]==li)&(counts>0)
            cohort=rows.loc[keep].copy();cohort['input_index']=np.flatnonzero(keep)
            if sampling=='first':
                cohort=cohort.sort_values(['code','observed_at','row_id'],kind='stable').drop_duplicates('code')
                assert cohort.code.is_unique;w_all=np.ones(len(cohort))
            else:
                cohort=cohort.sort_values(['code','observed_at','row_id'],kind='stable')
                bc=counts[cohort.input_index.to_numpy()].astype(float)
                if sampling=='all_global':w_all=bc/cohort.code.map(weeks_per_company).to_numpy(float)
                else:w_all=bc/cohort.groupby('code').code.transform('size').to_numpy(float)
                if len(cohort):scale[g]=cohort.code.nunique()/w_all.sum()
                cohort['w']=w_all
            cohort['source']=(cohort.entry_year>=year-3).astype(int);cohort['leaf']=g;cohort['seed']=seed;cohort['tree']=tree
            cohorts.append(cohort)
            recent=cohort[cohort.source==1];tau[g]=recent.annual_time.max() if len(recent) else 0.
            bt=pred['leaf_point'][g,max(0,np.searchsorted(edges,tau[g],side='right')-1)].copy()
            if tau[g]<30:bt=np.array([1.,0.,0.])
            if not len(recent):fallback[g]=True;reason[g]=1
            elif bt[0]==0:fallback[g]=True;reason[g]=2
            ident.append(dict(year=year,leaf=g,seed=seed,tree=int(tree),node=int(node),companies=cohort.code.nunique(),old_companies=int(cohort.code[cohort.source==0].nunique()),recent_companies=int(recent.code.nunique()),weeks=len(cohort),scale=scale[g],tau=tau[g],fallback=bool(fallback[g]),fallback_reason=int(reason[g])))
            for source in [0,1]:
                cc=cohort.source.to_numpy()==source;tt=cohort.annual_time.to_numpy()[cc];jj=cohort.annual_event.to_numpy()[cc]
                if typed:jj=cause_rows[cohort.input_index.to_numpy()[cc]]
                if sampling=='first':
                    for h,b in enumerate(edges):
                        a=b-30;b=min(b,tau[g])
                        if b<=a:continue
                        inside=(tt>a)&(tt<=b)
                        E[g,h,source]=np.maximum(0,np.minimum(tt,b)-a).sum()
                        d[g,h,source]=[(inside&(jj==k)).sum() for k in [1,2]]
                        nstart[g,h,source]=(tt>a).sum()
                else:
                    e,dd,n=exposure(tt,jj,w_all[cc],edges,tau[g]) if K==2 else exposure_k(tt,jj,w_all[cc],edges,tau[g],K)
                    if season=='exact':Ek_exact[g,:,source]=scale[g]*effective_exposure(tt,w_all[cc],doy_rows[cohort.input_index.to_numpy()[cc]],edges,tau[g],Qcal,Vcal)
                    E[g,:,source]=scale[g]*e;d[g,:,source]=scale[g]*dd;nstart[g,:,source]=scale[g]*n
                    if season=='calendar':Ephase[g,:,source]=scale[g]*phase_exposure(tt,w_all[cc],phase_rows[cohort.input_index.to_numpy()[cc]],edges,tau[g])
        offset+=len(cache['locations']);print('Leaf statistics',year,seed,offset,sampling,flush=True)
    # Effective cause-specific exposures (season, shift); plain E stays the observed weighted exposure.
    extra={}
    if variant:
        Ek=np.repeat(E[...,None],K,axis=-1)
        if season=='exact':Ek=Ek_exact;extra.update(season=g_season,season_phase=np.array('doy'),season_profile=profiles,season_causes=np.array(causes_mode),**({'season_mix_weight':np.array(season_info['mix_weight'])} if 'mix_weight' in season_info else {}))
        if season=='calendar':Ek=np.einsum('ghsm,mhk->ghsk',Ephase,g_season);extra.update(season=g_season,season_profile=s_profile,season_alpha=alpha,E_phase=Ephase)
        if evidence=='shift_leaf':
            ok=~fallback[:,None]&(E[:,:,1]>0)
            ratio=np.array([common_rate_ratio(d[:,:,0,k][ok],Ek[:,:,0,k][ok],d[:,:,1,k][ok],Ek[:,:,1,k][ok]) for k in range(K)])
            ratio=np.where(np.isfinite(ratio),ratio,1.);assert (ratio>0).all(),ratio
            Ek[:,:,0,:]=Ek[:,:,0,:]/ratio;extra.update(shift_ratio=ratio)
        extra.update(Ek=Ek)
    a_leaf=np.full(N,np.nan)
    for g in range(N):
        if fallback[g]:continue
        if evidence in ('leaf','shift_leaf'):
            S=np.flatnonzero(E[g,:,1]>0);assert np.all(edges[E[g,:,1]==0]-30>=tau[g])
            eo,en=Ek[g,S,0],Ek[g,S,1];do,dn=d[g,S,0],d[g,S,1]
            rates[0,g,S]=dn/en;rates[1,g,S]=(do+dn)/(eo+en);rates[2,g,S]=(dn+r*do)/(en+r*eo)
            fit=leaf_evidence(eo,do,en,dn,r);rates[3,g,S]=fit['lam'];aa[g,S]=fit['a'];a_leaf[g]=fit['a']
            solver.append(dict(year=year,leaf=g,atom=0,a=fit['a'],J=fit['J'],roots=fit['roots'],critical=0,self_error=fit['self_error'],scan_gap=fit['scan_gap'],kind=fit['kind']))
            continue
        for h in range(H):
            eo,en=E[g,h];do,dn=d[g,h];
            if en==0:
                assert edges[h]-30>=tau[g];continue
            if variant:
                eo,en=Ek[g,h,0],Ek[g,h,1]
                rates[0,g,h]=dn/en;rates[1,g,h]=(do+dn)/(eo+en);rates[2,g,h]=(dn+r*do)/(en+r*eo)
                fit=continuous_vec(eo,do,en,dn,r,check_scan=((g*H+h)%701==0))
            else:
                rates[0,g,h]=dn/en;rates[1,g,h]=(do+dn)/(eo+en);rates[2,g,h]=(dn+r*do)/(en+r*eo)
                fit=continuous(eo,do,en,dn,r,check_scan=((g*H+h)%701==0))
            rates[3,g,h]=fit['lam'];aa[g,h]=fit['a']
            solver.append(dict(year=year,leaf=g,atom=h+1,a=fit['a'],J=fit['J'],roots=fit['roots'],critical=fit['critical'],self_error=fit['self_error'],scan_gap=fit['scan_gap'],kind=fit['kind']))
    print('Leaf estimates',year,N,sampling,evidence,season,flush=True)
    routes=np.concatenate(route_parts,axis=1);train_routes=np.concatenate(train_parts,axis=1)
    assert np.array_equal(routes,pred['routes']) and routes.shape[1]==96 and offset==N
    model=dict(rates=rates,tau=tau,fallback=fallback,fallback_reason=reason,edges=edges,reference=pred['leaf_point'],a=aa,E=E,d=d,nstart=nstart,rho=np.array(r))
    if sampling!='first':model.update(scale=scale,sampling=np.array(sampling))
    if variant:
        model.update(evidence=np.array(evidence),season_mode=np.array(season),**extra)
        if evidence!='interval':model.update(a_leaf=a_leaf)
    np.savez_compressed(out/f'private/model_{year}.npz',**model)
    np.savez_compressed(out/f'private/routes_{year}.npz',routes=routes,train_routes=train_routes,row_ids=pred['row_ids'],company_ids=pred['company_ids'])
    pd.concat(cohorts,ignore_index=True).to_parquet(out/f'private/cohorts_{year}.parquet',index=False)
    csv(out/f'private/solver_{year}.csv',solver)
    if sampling=='first':
        for x in ident:del x['weeks'],x['scale']
    csv(out/f'private/leaves_{year}.csv',ident)
    audit=dict(status='passed',leaves=N,trees=96,training_rows=len(rows),test_rows=len(routes),identical_train_and_test_routes=True,
        max_self_error=max(x['self_error'] for x in solver),max_scan_gap=max(x['scan_gap'] for x in solver),multiple_stationary_intervals=sum(x['roots']>1 for x in solver),fallback_leaves=int(fallback.sum()),support_intervals=len(solver))
    if sampling!='first':audit.update(sampling=sampling,leaf_scale_min=float(scale.min()),leaf_scale_median=float(np.median(scale)),leaf_scale_max=float(scale.max()))
    if variant:
        audit.update(evidence=evidence,season=season)
        if evidence!='interval':
            al=a_leaf[np.isfinite(a_leaf)];audit.update(leaf_a_mean=float(al.mean()),leaf_a_median=float(np.median(al)),leaf_a_below_half_rho=float((al<r/2).mean()),leaf_a_zero=float((al<1e-12).mean()),leaf_a_at_rho=float((abs(al-r)<1e-10).mean()))
        if evidence=='shift_leaf':
            audit.update(recent_over_old_rate_ratio_delisting=float(extra['shift_ratio'][0]),recent_over_old_rate_ratio_recovery=float(extra['shift_ratio'][1]))
            if K==3:audit.update(recent_over_old_rate_ratio_delisting_trading=float(extra['shift_ratio'][2]),delisting_ratio_is_other_type=True)
        if season=='exact':
            names=['delisting_other','recovery','delisting_trading'] if typed else ['delisting','recovery']
            audit.update(season_causes=causes_mode,season_bins='24 half-months (1-15, 16-end)',season_phase='landmark day of year',**{f'season_profile_{n}':[float(x) for x in profiles[i]] for i,n in enumerate(names)},
                **{k:v for k,v in season_info.items() if k not in ('mode',)})
        if typed:audit.update(delisting_types=type_counts)
        if season=='calendar':audit.update(season_factor_delisting=[float(x) for x in s_profile[0]],season_factor_recovery=[float(x) for x in s_profile[1]],season_floor=0.01)
    savejson(out/f'audit/fit_{year}.json',audit)

if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]))
