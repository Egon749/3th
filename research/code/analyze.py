from core import *
import sys

def run(out):
    out=Path(out);bands=[];coverage=[];similarity=[];constraints=[]
    for y in [2023,2024,2025]:
        model=loadnp(out/f'private/model_{y}.npz');rt=loadnp(out/f'private/routes_{y}.npz');W=routing_matrix(rt['routes'],len(model['tau']))
        for method in METHODS+['B-grid','B-native','V1_Evidence']:
            d=pd.read_parquet(out/f'private/scores_{y}_{method}.parquet');base=d[d.months==18].set_index('row_id').sort_index();prev=np.zeros((len(base),4));last=np.zeros(len(base))
            for m in [6,12,18]:
                now=d[d.months==m].set_index('row_id').loc[base.index];h=now.h_days.to_numpy();cur=now[[f'IBS_{s}' for s in STATES]].to_numpy()*h[:,None]
                delta=cur-prev;contrib=delta/base.h_days.to_numpy()[:,None];ibs=delta/(h-last)[:,None]
                cc=pd.DataFrame(np.c_[contrib,ibs],index=base.code).groupby(level=0).mean()
                for k,state in enumerate(STATES):bands.append(dict(year=y,method=method,window=f'{int(m-6)}_{m}',state=state,contribution_to_18m_IBS=float(cc.iloc[:,k].mean()),band_IBS=float(cc.iloc[:,k+4].mean()),companies=len(cc),weeks=len(base)))
                prev=cur;last=h
            assert abs(sum(x['contribution_to_18m_IBS'] for x in bands if x['year']==y and x['method']==method and x['state']=='joint')-base.groupby('code').IBS_joint.mean().mean())<1e-12
        d=pd.read_parquet(out/f'private/scores_{y}_Recent.parquet');base=d[d.months==18];idx=pd.Index(rt['row_ids']).get_indexer(base.row_id);h=base.h_days.to_numpy();codes=base.code.to_numpy()
        phases=None
        if 'season' in model:
            test=pd.read_parquet(out/f'private/input_v1/baseline/data/{y}_test_rows.parquet',columns=['row_id','landmark']);assert np.array_equal(test.row_id,rt['row_ids'])
            phases=season_phase(model,test.landmark)
        tailfraction=np.zeros(len(base));eqtime=np.zeros(len(base));eqforest=np.zeros(len(base));maxdiff=np.zeros(len(base))
        for hh in np.unique(h):
            ii=h==hh;alltail=W@((np.maximum(0,hh-model['tau'])/hh)*(~model['fallback']))
            tailfraction[ii]=alltail[idx[ii]]
            ts=(np.arange(72)+.5)*hh/72;preds=[]
            for method in METHODS:
                p=row_predict(model,method,W,ts,phases)
                preds.append(p[idx[ii]])
            values=np.stack(preds);spread=values.max(0)-values.min(0)
            eqforest[ii]=(spread.max(-1)<1e-12).mean(-1);maxdiff[ii]=spread.max(axis=(1,2))
        df=pd.DataFrame(dict(code=codes,tail_time_fraction=tailfraction,same_forest_time_fraction=eqforest,max_method_spread=maxdiff))
        df.to_parquet(out/f'private/coverage_time_{y}.parquet',index=False)
        c=df.groupby('code').mean()
        coverage.append(dict(year=y,companies=len(c),weeks=len(base),mean_tail_time_weight=float(c.tail_time_fraction.mean()),sampled_same_four_method_time_fraction=float(c.same_forest_time_fraction.mean()),mean_max_method_spread=float(c.max_method_spread.mean()),similarity_grid='72 midpoint times per row over its own 18-calendar-month horizon; descriptive, not integral'))
        # Objective dominance against all three simple comparators, plus a fixed independent scan subset.
        r=float(model['rho']);min_gap=np.inf;selferr=0.;sample=0
        if 'a_leaf' in model:
            # Leaf-level evidence: the leaf objective (one compatibility switch) dominates the three simple readouts.
            Ek=model['Ek']
            for g in np.flatnonzero(np.isfinite(model['a_leaf'])):
                S=np.flatnonzero(model['E'][g,:,1]>0);args=(Ek[g,S,0],model['d'][g,S,0],Ek[g,S,1],model['d'][g,S,1],r)
                ours=leaf_objective(model['rates'][3,g,S],*args);gap=ours-max(leaf_objective(model['rates'][j,g,S],*args) for j in range(3));min_gap=min(min_gap,gap)
                if g%101==0:
                    f=leaf_evidence(*args);assert abs(f['lam']-model['rates'][3,g,S]).max()<1e-12 and abs(f['a']-model['a_leaf'][g])<1e-12;sample+=1
        elif 'Ek' in model:
            Ek=model['Ek']
            for g,hh in zip(*np.where(np.isfinite(model['a']))):
                args=(Ek[g,hh,0],model['d'][g,hh,0],Ek[g,hh,1],model['d'][g,hh,1],r)
                ours=interval_objective(model['rates'][3,g,hh],*args);gap=ours-max(interval_objective(model['rates'][j,g,hh],*args) for j in range(3));min_gap=min(min_gap,gap)
                if (g*len(model['edges'])+hh)%101==0:
                    f=continuous_vec(*args,check_scan=True);assert abs(f['lam']-model['rates'][3,g,hh]).max()<1e-12;sample+=1
        else:
          for g,hh in zip(*np.where(np.isfinite(model['a']))):
            eo,en=model['E'][g,hh];do,dn=model['d'][g,hh]
            def obj(t):return logR(t,en,dn)+np.logaddexp(np.log1p(-r),np.log(r)+logR(t,eo,do))
            ours=obj(model['rates'][3,g,hh]);gap=ours-max(obj(model['rates'][j,g,hh]) for j in range(3));min_gap=min(min_gap,gap)
            if (g*len(model['edges'])+hh)%101==0:
                f=continuous(eo,do,en,dn,r,check_scan=True);assert abs(f['lam']-model['rates'][3,g,hh]).max()<1e-12;sample+=1
        assert min_gap>-1e-9
        constraints.append(dict(year=y,min_objective_advantage_over_simple_points=float(min_gap),independent_dense_scan_intervals=sample))
    csv(out/'results/time_band_contributions.csv',bands);csv(out/'results/coverage_time.csv',coverage);csv(out/'results/objective_checks.csv',constraints)
    print('Analysis supplements completed',flush=True)

if __name__=='__main__':run(sys.argv[1])
