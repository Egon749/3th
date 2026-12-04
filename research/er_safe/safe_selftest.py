"""Independent numerical tests, including exact integration and guard decisions."""
import json
from pathlib import Path
import numpy as np
from er import recurse
from mixture import coefficients, optimum, certify, score_curves


def run(out):
    from run import js
    from selftest import run as er_tests
    old=out.with_name(out.stem+'_er.json');er_tests(old)
    tests=[];rng=np.random.default_rng(20261204)
    N,H=31,8;edges=np.arange(1,H+1)*30.
    P=np.stack([[recurse(rng.dirichlet([12,1,1],H)) for _ in range(N)] for _ in range(2)])
    horizon=rng.uniform(80,230,N);time=rng.uniform(1,250,N);events=rng.integers(0,3,N)
    L0,A,B=coefficients(P[0],P[1],edges,horizon,time,events)
    err=0.;independent=0.
    for gamma in [0,.137,.5,.913,1]:
        mix=(1-gamma)*P[0]+gamma*P[1]
        actual=score_curves(mix,edges,horizon,time,events)[0]
        err=max(err,float(abs(actual-(L0+2*gamma*B+gamma*gamma*A)).max()))
        assert mix.min()>=0 and abs(mix.sum(2)-1).max()<1e-12 and np.diff(mix[:,:,1:],axis=1).min()>=-1e-12
        # Separate exact integration splitting at both event and grid edges.
        for i in range(N):
            cuts=np.unique(np.r_[0,horizon[i],edges[edges<horizon[i]],time[i] if time[i]<horizon[i] else horizon[i]])
            raw=np.zeros(3)
            for lo,hi in zip(cuts[:-1],cuts[1:]):
                mid=(lo+hi)/2;idx=np.searchsorted(edges,mid,side='right')-1
                pred=np.array([1.,0.,0.]) if idx<0 else mix[i,idx]
                state=events[i] if events[i]>0 and time[i]<=mid else 0
                raw+=(hi-lo)*(pred-np.eye(3)[state])**2
            independent=max(independent,float(abs(raw/horizon[i]-actual[i,:3]).max()))
    assert err<1e-12 and independent<1e-12
    tests.append(dict(case='quadratic_identity_and_independent_event_time_integration',max_quadratic_error=err,max_integration_error=independent))
    for a,b,expect in [(1,-.3,.3),(1,.2,0),(1,-2,1),(0,0,0)]:
        g=optimum(a,b);assert g==expect
        assert 2*g*b+g*g*a<=1e-14
    tests.append(dict(case='interior_boundary_and_identity_optima',status='passed'))
    g=optimum(A[:,3].mean(),B[:,3].mean());loss=L0[:,3].mean()+2*g*B[:,3].mean()+g*g*A[:,3].mean()
    grid=np.linspace(0,1,1001);check=L0[:,3].mean()+2*grid*B[:,3].mean()+grid*grid*A[:,3].mean()
    assert loss<=check.min()+1e-12
    tests.append(dict(case='analytic_minimum_vs_1001_point_independent_search',gamma=g,status='passed'))
    a=certify(np.zeros(15),0,.05/3);assert a['gamma_deployed']==0 and a['reason']=='exact_baseline_identity'
    b=certify(np.full(100000,-.2),.4,.05/3);assert b['accepted'] and b['gamma_deployed']==.4
    c=certify(np.full(20,-.002),.4,.05/3);assert not c['accepted'] and c['gamma_deployed']==0
    tests.append(dict(case='guard_accept_reject_and_exact_identity',status='passed'))
    # A bad candidate is allowed to return gamma=0; no forced ER contribution.
    target=np.array([.7,.2,.1]);worse=np.array([.8,.1,.1]);A0=np.sum((worse-target)**2);B0=0.
    assert optimum(A0,B0)==0
    tests.append(dict(case='correct_baseline_never_forced_away',status='passed'))
    js(out,dict(status='passed',tests=tests,ER_selftest_status=json.loads(old.read_text())['status']))
    print('SAFE SELFTEST PASSED',len(tests),flush=True)
