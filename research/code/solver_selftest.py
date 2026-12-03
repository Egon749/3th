"""Self-test of the step-2 solvers on generated cases; needs no private data.
Writes <output>/solver_selftest.json and exits non-zero on failure. Usage: python -B code/solver_selftest.py OUTPUT_DIR
"""
from core import *
import sys

def main(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);rng=np.random.default_rng(20261203);res={}
    # 1. continuous_vec with common exposures reproduces the frozen continuous().
    dl=da=0.
    for i in range(4000):
        Eo=rng.uniform(0,300)*rng.integers(0,2) if i%7 else 0.;En=rng.uniform(1,300);r=float(rng.choice([.8,.9,.5]))
        do=rng.poisson(rng.uniform(0,3),2).astype(float)*(Eo>0);dn=rng.poisson(rng.uniform(0,3),2).astype(float)
        if i%3==0:do=do*rng.uniform(.1,1.5,2);dn=dn*rng.uniform(.1,1.5,2)
        a=continuous(Eo,do,En,dn,r,check_scan=(i%10==0));b=continuous_vec([Eo,Eo],do,[En,En],dn,r,check_scan=(i%10==0))
        if np.isfinite(a['lam']).all():dl=max(dl,float(np.abs(a['lam']-b['lam']).max()))
        if np.isfinite(a['a']):da=max(da,abs(a['a']-b['a']))
    res['vector_vs_frozen']=dict(cases=4000,max_rate_difference=dl,max_a_difference=da)
    # 2. Cause-specific exposures: dense scan never beats the enumerated optimum.
    gap=0.
    for i in range(1500):
        f=continuous_vec(rng.uniform(1,300,2),rng.poisson(2,2)*rng.uniform(.2,1.2,2),rng.uniform(1,300,2),rng.poisson(2,2)*rng.uniform(.2,1.2,2),.9,check_scan=True);gap=max(gap,f['scan_gap'])
    res['vector_dense_scan']=dict(cases=1500,max_scan_gap=gap)
    # 3. Leaf evidence: one interval equals continuous(); many intervals dominate the simple readouts.
    d1=0.
    for i in range(300):
        Eo,En=rng.uniform(1,300,2);do=rng.poisson(2,2)*1.;dn=rng.poisson(2,2)*1.
        a=continuous(Eo,do,En,dn,.9);b=leaf_evidence(np.full((1,2),Eo),do[None],np.full((1,2),En),dn[None],.9);d1=max(d1,float(np.abs(a['lam']-b['lam'][0]).max()),abs(a['a']-b['a']))
    dom=np.inf;gap=0.
    for i in range(200):
        H=int(rng.integers(5,90));Eo=np.repeat(rng.uniform(0,60,(H,1))*(rng.random((H,1))<.9),2,1);En=np.repeat(rng.uniform(1,60,(H,1)),2,1)
        shift=float(rng.choice([1.,.3,3.]));do=rng.poisson(.05*Eo/30*np.array([1,shift]))*rng.uniform(.3,1,(H,2));dn=rng.poisson(.05*En/30)*rng.uniform(.3,1,(H,2));do[Eo==0]=0
        f=leaf_evidence(Eo,do,En,dn,.9);gap=max(gap,f['scan_gap'])
        dom=min(dom,f['J']-max(leaf_objective(l,Eo,do,En,dn,.9) for l in [dn/En,(do+dn)/(Eo+En),(dn+.9*do)/(En+.9*Eo)]))
    res['leaf_evidence']=dict(single_interval_max_difference=d1,random_leaves=200,max_scan_gap=gap,min_objective_advantage=float(dom))
    # 4. Common rate ratio and seasonal profile recover known values on simulated Poisson data.
    Eo=rng.uniform(50,500,4000);En=rng.uniform(50,500,4000);base=rng.uniform(.001,.01,4000)
    hr=common_rate_ratio(rng.poisson(Eo*base),Eo,rng.poisson(En*base*1.7),En);res['rate_ratio']=dict(true=1.7,estimate=hr)
    n=200000;edges=30.*np.arange(1,40);ph=rng.integers(0,12,n);s_true=np.array([1,1,1,1,6,6,1,.2,.2,.2,1,1.]);s_true/=s_true.mean()
    t=np.full(n,edges[-1]);e=np.zeros(n,int);start=pd.to_datetime(dict(year=np.full(n,2001),month=ph+1,day=np.full(n,15)))
    # piecewise-constant hazard by calendar month of each 30-day interval (same mapping as the estimator)
    cmap=calendar_map(edges)
    for h in range(len(edges)):
        alive=(e==0)&(t==edges[-1]);lam=.004*s_true[cmap[ph[alive],h]]
        u=rng.exponential(1/lam);hit=u<30;idx=np.flatnonzero(alive)[hit];t[idx]=edges[h]-30+u[hit];e[idx]=1
    g,s,alpha=seasonal_profile(t,e,np.ones(n),ph,edges);est=s[0]/np.average(s[0])
    res['season']=dict(true=list(np.round(s_true/np.average(s_true),3)),estimate=list(np.round(est,3)),max_relative_error=float(np.max(np.abs(est/(s_true/np.average(s_true))-1))))
    ok=(res['vector_vs_frozen']['max_rate_difference']<1e-12 and res['vector_vs_frozen']['max_a_difference']<1e-10 and res['vector_dense_scan']['max_scan_gap']<1e-9
        and res['leaf_evidence']['single_interval_max_difference']<1e-10 and res['leaf_evidence']['max_scan_gap']<1e-9 and res['leaf_evidence']['min_objective_advantage']>-1e-9
        and abs(hr/1.7-1)<.05 and res['season']['max_relative_error']<.15)
    res['status']='passed' if ok else 'failed';savejson(out/'solver_selftest.json',res);print('SOLVER SELFTEST',res['status'],flush=True)
    if not ok:sys.exit(1)

if __name__=='__main__':main(sys.argv[1])
