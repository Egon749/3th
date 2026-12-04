import numpy as np
from pathlib import Path
from er import consonant,combine,readout,recurse,weighted_aj

def run(out):
    from run import js,primitive,losses
    rng=np.random.default_rng(20261204);tests=[];worst=0.
    for n in [0,1,10,100,1000]:
        b=consonant([.1,.2,.3],n,[True]*3);assert abs(sum(b.values())-1)<1e-12
        assert (b.get(7,0)>0);tests.append(dict(case='finite_support_retains_ignorance',n=n,Theta_mass=b.get(7,0)))
    # Independent direct two-evidence ER expression, including true ignorance.
    for _ in range(1000):
        b=[{1:.2,2:.3,7:.5},{1:.4,2:.1,7:.5}];r=rng.uniform(.01,.99,2);w=np.array([.5,.5]);B,K,R,a=combine(b,r,[True]*3)
        v={f:0. for f in [1,2,7]};den=0
        for f in v:
            v[f]=w[0]*(1-r[1])*b[0][f]+w[1]*(1-r[0])*b[1][f]
            v[f]+=w.prod()*sum(mb*mc for fb,mb in b[0].items() for fc,mc in b[1].items() if fb&fc==f)
            den+=v[f]
        err=max(abs(B[f]-v[f]/den) for f in v);worst=max(worst,err);assert err<1e-12
    tests.append(dict(case='full_ER_matches_independent_formula',replicates=1000,max_error=worst))
    B,*_=combine([{7:1},{7:1}],[1,1],[True]*3);assert B=={7:1};assert np.array_equal(readout(B),[1/3,1/3,1/3])
    B,*_=combine([{1:1},{2:1}],[0,0],[True]*3);assert B=={7:1}
    tests.append(dict(case='no_evidence_or_zero_reliability_returns_uniform_available_sources',status='passed'))
    # An unavailable recent source is excluded from the frame.
    b=consonant([0,.2,.1],3,[False,True,True]);assert not any(f&1 for f in b);assert readout(b)[0]==0
    tests.append(dict(case='unsupported_source_never_treated_as_zero_risk',status='passed'))
    q,_,_=weighted_aj(np.array([10.,20.,30.]),np.array([0,2,0]),np.ones(3),np.array([10.,20.,30.,60.]))
    assert q[0,1]==0 and q[1,1]==0 and np.isnan(q[3]).all()
    qold=np.array([.8,.1,.1]);b=consonant([.12,.15,.1],4,[True]*3);a=readout(b);mix=a@np.stack([q[0],qold,qold]);assert mix[1]>0
    tests.append(dict(case='zero_recent_D_allows_positive_ancestor_D',recent_D=float(q[0,1]),ER_D=float(mix[1]),unsupported_tail='NaN'))
    err=0.
    for _ in range(1000):
        qq=rng.dirichlet([3,1,1],size=40);p=recurse(qq);err=max(err,float(abs(p.sum(1)-1).max()));assert np.diff(p[:,1:],axis=0).min()>=-1e-12
    tests.append(dict(case='CIF_recursion',curves=1000,intervals=40000,max_sum_error=err))
    # Validate reused exact IBS primitive by separate direct integration.
    q=rng.dirichlet([3,1,1],size=10);p=recurse(q);grid=np.arange(1,11)*30.;h=np.array([271.]);t=np.array([115.]);event=np.array([1]);z=losses(primitive(p[None,:,1:],grid),h,t,event)[0][0]
    cuts=np.unique(np.r_[0,grid[grid<h[0]],t,h]);raw=np.zeros(3)
    for lo,hi in zip(cuts[:-1],cuts[1:]):
        mid=(lo+hi)/2;idx=np.searchsorted(grid,mid,side='right')-1;pp=np.array([1,0,0]) if idx<0 else p[idx];yy=np.eye(3)[0 if mid<t[0] else 1];raw+=(hi-lo)*(pp-yy)**2
    raw/=h[0];assert np.max(abs(z[:3]-raw))<1e-12
    tests.append(dict(case='exact_IBS_independent_check',max_error=float(np.max(abs(z[:3]-raw)))))
    # Every available frame has a neutral vacuous readout, including ancestor-only.
    for frame in range(1,8):
        expected=np.array([bool(frame&b) for b in [1,2,4]],float);expected/=expected.sum()
        assert np.allclose(readout({frame:1.}),expected,rtol=0,atol=1e-15)
    assert np.allclose(readout({5:.8,2:.2}),[.4,.2,.4],rtol=0,atol=1e-15)
    assert np.allclose(readout({7:.96,1:.04}),[.36,.32,.32],rtol=0,atol=1e-15)
    from itertools import permutations
    mass={1:.1,3:.2,5:.25,7:.45};alpha=readout(mass)
    for perm in permutations(range(3)):
        renamed={sum(1<<perm[j] for j in range(3) if f&(1<<j)):v for f,v in mass.items()}
        got=readout(renamed)
        assert np.max(abs(got[list(perm)]-alpha))<1e-15
    tests.append(dict(case='all_available_frames_and_source_permutations_symmetric',frames=7,permutations=6,status='passed'))
    js(out,dict(status='passed',tests=tests))
    print('SELFTEST PASSED',len(tests),flush=True)
