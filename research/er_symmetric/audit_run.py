"""Read-only independent checks after the fixed experiment; no fitting changes."""
import argparse,sys,json,hashlib,platform,subprocess,importlib.metadata,re
from pathlib import Path
import numpy as np,pandas as pd
from run import CFG,load,digest,js,csv,hierarchy,roles
from er import weighted_aj,readout,recurse

def independent_er(betas,rs,av):
    theta=int(np.array([1,2,4])[av].sum());active=[b for b,r in zip(betas,rs) if r>0 and b!={theta:1.}];rr=[r for b,r in zip(betas,rs) if r>0 and b!={theta:1.}]
    if not active:return {theta:1.}
    if len(active)==1:return active[0]
    a,b=active;r,s=rr;M={}
    for f,m in a.items():M[f]=M.get(f,0)+.5*(1-s)*m
    for f,m in b.items():M[f]=M.get(f,0)+.5*(1-r)*m
    for f,m in a.items():
        for g,n in b.items():
            if f&g:M[f&g]=M.get(f&g,0)+.25*m*n
    Z=sum(M.values());assert Z>0
    return {f:m/Z for f,m in M.items()}

def run(root,v):
    before=json.loads((root/'audit/code_before_fit.json').read_text());here=Path(__file__).resolve().parent
    for f in ['protocol.json','er.py','run.py','selftest.py']:assert digest(here/f)==before[f]
    assert json.loads((root/'audit/control_regression.json').read_text())['status']=='passed'
    # Preserve the original company role assignment exactly despite the new version name.
    max_role_error=0
    for y in CFG['years']:
        rows=pd.read_parquet(v/f'baseline/data/{y}_train_rows.parquet');codes=np.unique(rows.code.astype(str))
        original_roles=np.array([int.from_bytes(hashlib.sha256(('fdrsf_er_network_v1_20261204:'+str(c)).encode()).digest()[:8],'big')%6 for c in codes])
        assert np.array_equal(original_roles,roles(codes))
    # Independent full-array checks, including each leaf's supported tail.
    max_sum=0;max_alpha=0;weight_stats=[]
    for y in CFG['years']:
        m=load(root/f'year_{y}/private/model_{y}.npz');C=m['curves'];finite=np.isfinite(C).all(-1);max_sum=max(max_sum,float(np.max(abs(C.sum(-1)[finite]-1))));assert np.nanmin(C)>=-1e-12
        assert np.nanmin(np.diff(C[:,:,:,1:],axis=2))>=-1e-12
        sums=m['mass'].sum(2);ok=np.isfinite(sums);assert np.max(abs(sums[ok]-1))<1e-12
        a=m['alpha'];re=np.zeros_like(a)
        for focal in range(1,8):
            for k in range(3):
                if focal&(1<<k):re[:,:,k]+=m['mass'][:,:,focal]/focal.bit_count()
        max_alpha=max(max_alpha,float(np.nanmax(abs(a-re))));assert max_alpha<1e-12
        d=pd.read_parquet(root/f'year_{y}/private/ER_diagnostics_{y}.parquet')
        for day in [180,360,540]:
            z=d[d.day==day];weight_stats.append(dict(year=y,day=day,leaves=len(z),no_active_modules=int((z.active==0).sum()),one_active_module=int((z.active==1).sum()),two_active_modules=int((z.active==2).sum()),mean_ancestor_weight=float(z.ancestor_weight.mean()),mean_Theta_mass=float(np.nanmean(m['mass'][:,np.searchsorted(m['edges'],day),7]))))
    # Reconstruct a deterministic 2024 branch from stored betas, with a distinct ER formula;
    # independently recompute all its beta masses from explicit per-company squared errors.
    year=2024;seed=17;ti=0;c=load(v/f'cache/{year}_final_seed{seed}.npz');original=load(v/f'baseline/models/{year}_B_{seed}.npz');tree=json.loads(str(original['metadata']))['trees'][ti];edges=c['edges'];left=np.r_[0,edges[:-1]];H=len(edges)
    rows=pd.read_parquet(v/f'baseline/data/{year}_train_rows.parquet');codes,ci=np.unique(rows.code.astype(str),return_inverse=True);nweek=np.bincount(ci);rr=roles(codes);recent=rows.entry_year.to_numpy()>=year-3
    cap=(pd.Timestamp(f'{year}-01-01',tz='Asia/Shanghai')-pd.to_datetime(rows.observed_at)).dt.total_seconds().to_numpy()/86400;t=c['time'];event=c['event'];mult=c['bootstrap_counts'][ti,c['company_index']];w=mult/nweek[ci]
    mapping,desc,anc,ancnodes,feat=hierarchy(tree,c['locations'],ti);leaf=min(mapping);ancestor=anc[leaf]
    evidence=json.loads((root/f'year_{year}/private/evidence_{year}.json').read_text());lookup={(e['node'],e['module'],e['day']):e for e in evidence if e['seed']==seed and e['tree']==ti}
    rel=pd.read_csv(root/f'year_{year}/results/reliability.csv');rel=rel[(rel.seed==seed)&(rel.tree==ti)]
    def raw(ni,source):
        keep=np.isin(c['train_routes'][:,ti],desc[ni])&(mult>0)
        if source<2:keep&=recent if source==0 else ~recent
        return weighted_aj(t[keep],event[keep],w[keep],edges)[0]
    parent=raw(0,2);maxbeta=0;checked=0;allparents={0:parent}
    for ni in list(dict.fromkeys([ancestor,leaf])):
        if ni==0:continue
        layer='leaf' if ni==leaf else 'ancestor';groups=[3,4,5] if layer=='leaf' else [0,1,2];p=allparents[anc[ni]] if layer=='leaf' else allparents[0]
        Q=np.stack([raw(ni,0),raw(ni,1),p],axis=1);result=np.full((H,3),np.nan);rs=rel[rel.layer==layer].sort_values('module').reliability.to_numpy()
        for h,b in enumerate(edges):
            av=np.isfinite(Q[h]).all(1)
            if not av[2]:break
            betas=[]
            for module in range(2):
                saved=lookup[(ni,module,int(b))];beta={int(k):v for k,v in saved['beta'].items()}
                ix=np.flatnonzero(np.isin(c['train_routes'][:,ti],desc[ni])&(mult==0)&recent&(rr[ci]==groups[module])&(t>left[h])&(cap>=b));assert not np.any(mult[ix]>0)
                companyloss=[]
                for co in np.unique(ci[ix]):
                    ii=ix[ci[ix]==co];truth=np.eye(3)[np.where((event[ii]>0)&(t[ii]<=b),event[ii],0)]
                    companyloss.append(((Q[h,av][None,:,:]-truth[:,None,:])**2).sum(-1).mean(0)/2)
                n=len(companyloss);assert n==saved['n_companies'];bits=np.array([1,2,4])[av]
                if n==0:expected={int(bits.sum()):1.}
                else:
                    L=np.mean(companyloss,axis=0);eps=np.sqrt(np.log(2*len(L)/.05)/(2*n));pi=eps/(eps+L-L.min());order=np.argsort(-pi);expected={};focal=0
                    for i,j in enumerate(order):
                        focal|=int(bits[j]);z=pi[j]-(pi[order[i+1]] if i+1<len(order) else 0.)
                        if z>0:expected[focal]=expected.get(focal,0)+float(z)
                err=max(abs(expected.get(f,0)-beta.get(f,0)) for f in set(expected)|set(beta));maxbeta=max(maxbeta,err);assert err<1e-12;checked+=1;betas.append(beta)
            B=independent_er(betas,rs,av);result[h]=readout(B)@np.nan_to_num(Q[h])
        allparents[ni]=result
    frozen=load(root/f'year_{year}/private/model_{year}.npz');g=mapping[leaf];qe=float(np.nanmax(abs(allparents[leaf]-frozen['q'][0,g])));ce=float(np.nanmax(abs(recurse(allparents[leaf])-frozen['curves'][0,g])));assert max(qe,ce)<1e-12
    # Mixing identical conditional probabilities is idempotent, unlike multiplying outcome probabilities.
    q=np.array([.9,.08,.02]);a=np.array([.2,.3,.5]);assert np.max(abs(a@np.repeat(q[None],3,axis=0)-q))<1e-15
    csv(root/'compare/ignorance_diagnostics.csv',weight_stats)
    result=dict(status='passed',fit_code_and_protocol_unchanged=True,frozen_controls_and_routes_verified=True,company_roles_identical=True,max_full_supported_probability_sum_error=max_sum,max_mass_readout_error=max_alpha,independent_branch=dict(year=year,seed=seed,tree=ti,node=leaf,ancestor=ancestor,beta_cases=checked,max_beta_error=maxbeta,max_transition_error=qe,max_CIF_error=ce),identical_transition_mixture_idempotent=True)
    js(root/'audit/independent_audit.json',result)
    versions={p:importlib.metadata.version(p) for p in ['numpy','pandas','scipy','pyarrow','matplotlib']};js(root/'audit/environment.json',dict(python=platform.python_version(),dependencies=versions,slurm_accounting='disabled; scontrol snapshots retained',runtime_host='lemon'))
    print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--v1-root',type=Path,required=True);a=p.parse_args();run(a.run,a.v1_root)
