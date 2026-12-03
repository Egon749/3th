from core import *
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vendor'))
from exact_decomposition import CIFExpansion,region_indicator

def run(out):
    out=Path(out);v=out/'private/input_v1';records=[];cohortchecks=[];a_summary=[]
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
                    assert eerr<1e-10 and np.allclose(ds,model['d'][g,:,source].sum(0),rtol=1e-10,atol=1e-10)
                else:
                    ee=np.minimum(t,tau).sum();eerr=abs(ee-model['E'][g,:,source].sum())
                    ds=np.array([((t<=tau)&(j==k)).sum() for k in [1,2]])
                    assert eerr<1e-7 and np.array_equal(ds,model['d'][g,:,source].sum(0))
                cohortchecks.append(dict(year=y,leaf=int(g),source=source,exposure_error=eerr))
        testtimes=np.unique(np.r_[0.,np.arange(0,model['edges'][-1]+1,7.5),model['tau'],np.nextafter(model['tau'],np.inf)])
        W=routing_matrix(routes['routes'],len(model['tau']))
        probes=X[np.unique(np.linspace(0,len(X)-1,32,dtype=int))].copy()
        probes=np.r_[probes,np.full((1,X.shape[1]),np.nan)]
        trainids=np.unique(np.linspace(0,len(X)-1,256,dtype=int));times=np.unique(np.r_[0,30,90,180,360,540,730,model['edges'][-1]])
        for method in METHODS:
            leaf=leaf_predict(model,method,testtimes)
            assert leaf.min()>-1e-12 and abs(leaf.sum(-1)-1).max()<1e-12
            assert np.diff(leaf[:,:,1:],axis=1).min()>-1e-12 and np.diff(leaf[:,:,0],axis=1).max()<1e-12
            expected=(W@leaf_predict(model,method,times).reshape(len(leaf),-1)).reshape(len(routes['routes']),len(times),3)
            exp=CIFExpansion()
            for attr in ['n_features','reference_n','features','low','high','missing','mass']:setattr(exp,attr,getattr(exp0,attr).copy() if isinstance(getattr(exp0,attr),np.ndarray) else getattr(exp0,attr))
            exp.grid=times;exp.coefficients=leaf_predict(model,method,times)/96;exp.mu=np.einsum('i,itk->tk',exp.mass.prod(1),exp.coefficients);exp._index()
            errors=[]
            for xx,rr in [(X[trainids],routes['train_routes'][trainids])]:
                target=sum(exp.coefficients[rr[:,j]] for j in range(96));errors.append(float(abs(exp.predict(xx)-target).max()))
            components=np.broadcast_to(exp.mu,(len(probes),*exp.mu.shape)).copy()
            for j in exp.mains:components+=exp.component(probes,(j,))
            for pair in exp.pairs:components+=exp.component(probes,pair)
            errors.append(float(abs(components-exp.predict(probes)).max()))
            pth=out/f'private/expansion_{y}_{method}.npz';exp.save(pth);reload=CIFExpansion.load(pth)
            re=float(abs(reload.predict(probes)-exp.predict(probes)).max());assert re==0 and max(errors)<1e-10
            # Complete leaf curve representation retained per member, 9 x 4 copies, no fitting.
            info=pd.read_csv(out/f'private/leaves_{y}.csv')
            for seed,g in info.groupby('seed'):
                ids=g.leaf.to_numpy(int)
                np.savez_compressed(out/f'private/member_{y}_{seed}_{method}.npz',rates=model['rates'][METHODS.index(method),ids],tau=model['tau'][ids],fallback=model['fallback'][ids],edges=model['edges'],reference=model['reference'][ids],features=exp.features[ids],low=exp.low[ids],high=exp.high[ids],missing=exp.missing[ids],tree=g.tree.to_numpy(int),node=g.node.to_numpy(int),member_weight=1/3,tree_weight=1/32)
            records.append(dict(year=y,method=method,min_probability=float(leaf.min()),max_sum_error=float(abs(leaf.sum(-1)-1).max()),min_CIF_increment=float(np.diff(leaf[:,:,1:],axis=1).min()),max_D_plus_R=float(leaf[:,:,1:].sum(-1).max()),reconstruction_error=max(errors),reload_error=re,Q_mass_error=qerr,q_max=2,trees=96,evaluation_rows=len(expected)))
        informative=np.isfinite(model['a'])&(model['E'][:,:,0]>0)&(model['E'][:,:,1]>0)
        a=model['a'][informative];r=float(model['rho'])
        a_summary.append(dict(year=y,intervals=len(a),rho_old=r,mean_a=float(a.mean()),median_a=float(np.median(a)),p10=float(np.quantile(a,.1)),p90=float(np.quantile(a,.9)),min_a=float(a.min()),max_a=float(a.max()),fraction_a_below_0_1=float((a<.1).mean()),fraction_a_below_half_rho=float((a<r/2).mean()),fraction_at_rho=float((abs(a-r)<1e-10).mean()),fallback_leaves=int(model['fallback'].sum()),no_recent_leaves=int((model['fallback_reason']==1).sum()),zero_reference_S_leaves=int((model['fallback_reason']==2).sum())))
    csv(out/'results/structural_verification.csv',records);csv(out/'results/effective_coefficient_summary.csv',a_summary)
    savejson(out/'audit/verification.json',dict(status='passed',cohort_source_checks=len(cohortchecks),max_exposure_error=max(x['exposure_error'] for x in cohortchecks),max_reconstruction_error=max(x['reconstruction_error'] for x in records),all_methods_same_cohorts=True,member_copies=36,no_training=True))
    print('VERIFIED',len(records),'annual-methods',flush=True)

if __name__=='__main__':run(sys.argv[1])
