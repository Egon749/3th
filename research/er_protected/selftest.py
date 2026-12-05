import json
from pathlib import Path
import numpy as np
from math_core import *

def run(out):
    checks=[]
    B=np.array([[[.7,.1,.2],[.2,.3,.5]],[[.9,.05,.05],[.7,.1,.2]]])
    C=np.array([[[.6,.1,.3],[.05,.1,.85]],[[.9,.05,.05],[.8,.1,.1]]])
    T,cap=recovery_target(B,C)
    assert np.allclose(cap,[.2/.35,1]) and np.array_equal(T[:,:,1],B[:,:,1])
    assert np.array_equal(mix(B,T,0),B); checks.append('endpoint_cap_and_delisting_identity')
    Z,_=recovery_target(B,C,np.zeros(2));assert np.allclose(Z,B);checks.append('zero_support_no_update')
    U,_=recovery_target(B,C,np.ones(2));V,_=recovery_target(B,C,np.ones(2)*.5)
    assert np.allclose(V-B,(U-B)/2);checks.append('external_shrinkage_not_normalized_away')
    g,r=scalar_fit([1,0,1,2],[-.4,0,-.1,-.5]);assert abs(g-.2)<1e-12
    g,r=scalar_fit([1,0,1,2],[-.4,0,.1,-.5]);assert g==0;checks.append('scalar_component_constraint')
    G=np.tile(np.eye(3)[None],(4,1,1));b=np.tile([-.1,-.2,-.05],(4,1));L=np.ones(4)
    w,r=simplex_fit(L,b,G);assert np.max(abs(w[1:]-[.1,.2,.05]))<1e-6
    w,r=simplex_fit(L,b,G,maximin=True);assert r['maximin_gain']>.05;checks.append('convex_quadratic_and_double_gain')
    b=-b;w,r=simplex_fit(L,b,G);assert np.max(abs(w-[1,0,0,0]))<1e-8;checks.append('baseline_always_feasible')
    p=Path(out);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x') as f:json.dump(dict(status='passed',checks=checks),f,indent=2)
    print('SELFTEST PASSED',len(checks),flush=True)

if __name__=='__main__':
    import sys
    run(sys.argv[1])
