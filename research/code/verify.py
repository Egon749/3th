from core import *
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vendor'))
from exact_decomposition import CIFExpansion,region_indicator

def run(out):
    out=Path(out);v=out/'private/input_v1';records=[];cohortchecks=[];a_summary=[];leaf_summary=[]
    for y in [2023,2024,2025]:
        model=loadnp(out/f'private/model_{y}.npz');routes=loadnp(out/f'private/routes_{y}.npz');X=loadnp(v/f'baseline/data/{y}_train.npz')['X_B']
        exp0=CIFExpansion.load(v/f'explanation_example/{y}_Evidence_expansion.npz')
        assert int((exp0.features>=0).sum(1).max())<=2
        qerr=0.
        for col in [0,1]:
            for leaf,j in enumerate(exp0.features[:,col]):
                if j>=0:qerr=max(qerr,abs(region_indicator(X[:,j],exp0.low[leaf,col],exp0.high[leaf,col],exp0.missing[leaf,col]).mean()-exp0.mass[leaf,col]))
        assert qerr<1e-14
        cohort=pd.read_parquet(out/f'private/cohorts_{y}.parquet')
        weighted='w' in cohort.columns
        dm=model['d'] if model['d'].shape[-1]==2 else np.stack([model['d'][...,0]+model['d'][...,2],model['d'][...,1]],-1)  # typed: D_other+D_trade
        for g,f in cohort.groupby('leaf'):
            if weighted:
                # All-weeks designs: weighted sums times the leaf factor; factor restores distinct-company total.
                assert (f.w>0).all() and abs(model['scale'][g]*f.w.sum()-f.code.nunique())<1e-9*max(1,f.code.nunique())
            else:assert f.code.is_unique
            for source in [0,1]:
                cc=f[f.source==source];t=cc.annual_time.to_numpy();j=cc.annual_event.to_numpy();tau=model['tau'][g]
                if weighted:
                    w=cc.w.to_numpy()*model['scale'][g]
                    ee=(w*np.minimum(t,tau)).sum();eerr=abs(ee-model['E'][g,:,source].sum())/max(1.,ee)
                    ds=np.array([(w*((t<=tau)&(j==k))).sum() for k in [1,2]])
                    assert eerr<1e-10 and np.allclose(ds,dm[g,:,source].sum(0),rtol=1e-10,atol=1e-10)
                else:
                    ee=np.minimum(t,tau).sum();eerr=abs(ee-model['E'][g,:,source].sum())
                    ds=np.array([((t<=tau)&(j==k)).sum() for k in [1,2]])
                    assert eerr<1e-7 and np.array_equal(ds,dm[g,:,source].sum(0))
                cohortchecks.append(dict(year=y,leaf=int(g),source=source,exposure_error=eerr))
        if 'Ek' in model:
            # Effective exposures: sum over landmark months equals observed exposure; season and shift as stored.
            Ek=np.repeat(model['E'][...,None],2,axis=-1)
            Ek=np.repeat(model['E'][...,None],model['d'].shape[-1],axis=-1)
            if 'E_phase' in model:
                assert np.allclose(model['E_phase'].sum(-1),model['E'],rtol=1e-11,atol=1e-9)
                Ek=np.einsum('ghsm,mhk->ghsk',model['E_phase'],model['season'])
            if str(model.get('season_phase',''))=='doy':
                # Exact calendar: recompute every leaf's effective exposure from the stored profiles and the cohorts.
                Q,V=calendar_integrals(model['season_profile'],int(model['edges'][-1]));assert np.array_equal(season_table(Q,model['edges']),model['season'])
                doy=landmark_doy(cohort.observed_at);Ek=np.zeros_like(model['Ek'])
                for g,f in cohort.groupby('leaf'):
                    for source in [0,1]:
                        m=(f.source==source).to_numpy();ff=f[m]
                        Ek[g,:,source]=model['scale'][g]*effective_exposure(ff.annual_time.to_numpy(),ff.w.to_numpy(),doy[f.index.to_numpy()[m]],model['edges'],model['tau'][g],Q,V)
            if 'shift_ratio' in model:Ek[:,:,0,:]=Ek[:,:,0,:]/model['shift_ratio']
            assert np.allclose(Ek,model['Ek'],rtol=1e-12,atol=1e-12)
        testtimes=np.unique(np.r_[0.,np.arange(0,model['edges'][-1]+1,7.5),model['tau'],np.nextafter(model['tau'],np.inf)])
        W=routing_matrix(routes['routes'],len(model['tau']))
        probes=X[np.unique(np.linspace(0,len(X)-1,32,dtype=int))].copy()
        probes=np.r_[probes,np.full((1,X.shape[1]),np.nan)]
        trainids=np.unique(np.linspace(0,len(X)-1,256,dtype=int));times=np.unique(np.r_[0,30,90,180,360,540,730,model['edges'][-1]])
        seasonal='season' in model;doy_phase=str(model.get('season_phase',''))=='doy'
        # Probability checks run for every phase; the order-two expansion is checked and saved for 12 phases
        # (monthly models: each month; day-of-year models: the 1st of each month).
        firsts=[int(x) for x in pd.date_range('2001-01-01',periods=12,freq='MS').dayofyear-1]
        phases=(range(365) if doy_phase else range(12)) if seasonal else [None]
        for method in METHODS:
          # Seasonal models: each landmark month (0-11) has its own leaf curves; all checks run per month.
          worst=dict(min_probability=np.inf,max_sum_error=0.,min_CIF_increment=np.inf,max_D_plus_R=0.,reconstruction_error=0.,reload_error=0.)
          for phase in phases:
            leaf=leaf_predict(model,method,testtimes,phase)
            assert leaf.min()>-1e-12 and abs(leaf.sum(-1)-1).max()<1e-12
            assert np.diff(leaf[:,:,1:],axis=1).min()>-1e-12 and np.diff(leaf[:,:,0],axis=1).max()<1e-12
            worst.update(min_probability=min(worst['min_probability'],float(leaf.min())),max_sum_error=max(worst['max_sum_error'],float(abs(leaf.sum(-1)-1).max())),min_CIF_increment=min(worst['min_CIF_increment'],float(np.diff(leaf[:,:,1:],axis=1).min())),max_D_plus_R=max(worst['max_D_plus_R'],float(leaf[:,:,1:].sum(-1).max())))
            if doy_phase and phase not in firsts:continue
            expected=(W@leaf_predict(model,method,times,phase).reshape(len(leaf),-1)).reshape(len(routes['routes']),len(times),3)
            exp=CIFExpansion()
            for attr in ['n_features','reference_n','features','low','high','missing','mass']:setattr(exp,attr,getattr(exp0,attr).copy() if isinstance(getattr(exp0,attr),np.ndarray) else getattr(exp0,attr))
            exp.grid=times;exp.coefficients=leaf_predict(model,method,times,phase)/96;exp.mu=np.einsum('i,itk->tk',exp.mass.prod(1),exp.coefficients);exp._index()
            errors=[]
            for xx,rr in [(X[trainids],routes['train_routes'][trainids])]:
                target=sum(exp.coefficients[rr[:,j]] for j in range(96));errors.append(float(abs(exp.predict(xx)-target).max()))
            components=np.broadcast_to(exp.mu,(len(probes),*exp.mu.shape)).copy()
            for j in exp.mains:components+=exp.component(probes,(j,))
            for pair in exp.pairs:components+=exp.component(probes,pair)
            errors.append(float(abs(components-exp.predict(probes)).max()))
            pth=out/(f'private/expansion_{y}_{method}.npz' if phase is None else f'private/expansion_{y}_{method}_d{phase:03d}.npz' if doy_phase else f'private/expansion_{y}_{method}_m{phase+1:02d}.npz');exp.save(pth);reload=CIFExpansion.load(pth)
            re=float(abs(reload.predict(probes)-exp.predict(probes)).max());assert re==0 and max(errors)<1e-10
            worst.update(min_probability=min(worst['min_probability'],float(leaf.min())),max_sum_error=max(worst['max_sum_error'],float(abs(leaf.sum(-1)-1).max())),min_CIF_increment=min(worst['min_CIF_increment'],float(np.diff(leaf[:,:,1:],axis=1).min())),
                max_D_plus_R=max(worst['max_D_plus_R'],float(leaf[:,:,1:].sum(-1).max())),reconstruction_error=max(worst['reconstruction_error'],max(errors)),reload_error=max(worst['reload_error'],re))
            # Complete leaf curve representation retained per member, 9 x 4 copies, no fitting.
          info=pd.read_csv(out/f'private/leaves_{y}.csv')
          for seed,g in info.groupby('seed'):
              ids=g.leaf.to_numpy(int)
              np.savez_compressed(out/f'private/member_{y}_{seed}_{method}.npz',rates=model['rates'][METHODS.index(method),ids],tau=model['tau'][ids],fallback=model['fallback'][ids],edges=model['edges'],reference=model['reference'][ids],features=exp.features[ids],low=exp.low[ids],high=exp.high[ids],missing=exp.missing[ids],tree=g.tree.to_numpy(int),node=g.node.to_numpy(int),member_weight=1/3,tree_weight=1/32,**({'season':model['season']} if seasonal else {}))
          if seasonal:records.append(dict(year=y,method=method,**worst,Q_mass_error=qerr,q_max=2,trees=96,evaluation_rows=len(expected),landmark_phases=365 if doy_phase else 12,expansion_phases=12))
          else:records.append(dict(year=y,method=method,min_probability=float(leaf.min()),max_sum_error=float(abs(leaf.sum(-1)-1).max()),min_CIF_increment=float(np.diff(leaf[:,:,1:],axis=1).min()),max_D_plus_R=float(leaf[:,:,1:].sum(-1).max()),reconstruction_error=max(errors),reload_error=re,Q_mass_error=qerr,q_max=2,trees=96,evaluation_rows=len(expected)))
        informative=np.isfinite(model['a'])&(model['E'][:,:,0]>0)&(model['E'][:,:,1]>0)
        a=model['a'][informative];r=float(model['rho'])
        if 'a_leaf' in model:
            al=model['a_leaf'][np.isfinite(model['a_leaf'])]
            leaf_summary.append(dict(year=y,leaves=len(al),rho_old=r,mean_a=float(al.mean()),median_a=float(np.median(al)),p10=float(np.quantile(al,.1)),p90=float(np.quantile(al,.9)),fraction_a_zero=float((al<1e-12).mean()),fraction_a_below_0_1=float((al<.1).mean()),fraction_a_below_half_rho=float((al<r/2).mean()),fraction_at_rho=float((abs(al-r)<1e-10).mean()),**({'shift_ratio_delisting':float(model['shift_ratio'][0]),'shift_ratio_recovery':float(model['shift_ratio'][1])} if 'shift_ratio' in model else {})))
        a_summary.append(dict(year=y,intervals=len(a),rho_old=r,mean_a=float(a.mean()),median_a=float(np.median(a)),p10=float(np.quantile(a,.1)),p90=float(np.quantile(a,.9)),min_a=float(a.min()),max_a=float(a.max()),fraction_a_below_0_1=float((a<.1).mean()),fraction_a_below_half_rho=float((a<r/2).mean()),fraction_at_rho=float((abs(a-r)<1e-10).mean()),fallback_leaves=int(model['fallback'].sum()),no_recent_leaves=int((model['fallback_reason']==1).sum()),zero_reference_S_leaves=int((model['fallback_reason']==2).sum())))
    csv(out/'results/structural_verification.csv',records);csv(out/'results/effective_coefficient_summary.csv',a_summary)
    if leaf_summary:csv(out/'results/effective_coefficient_leaf_summary.csv',leaf_summary)
    savejson(out/'audit/verification.json',dict(status='passed',cohort_source_checks=len(cohortchecks),max_exposure_error=max(x['exposure_error'] for x in cohortchecks),max_reconstruction_error=max(x['reconstruction_error'] for x in records),all_methods_same_cohorts=True,member_copies=36,no_training=True))
    print('VERIFIED',len(records),'annual-methods',flush=True)

if __name__=='__main__':run(sys.argv[1])
