import numpy as np
from common import js,aj,recurse,primitive,losses,conditional_losses,company_scores
from evidence import consonant,combine,readout,BITS


def run(out):
 tests=[];rng=np.random.default_rng(20261204)
 # True ignorance is retained as mass, while decision returns the Pooled expert.
 for mask in range(1,16,2):
  av=np.array([bool(mask&b) for b in BITS]);m={mask:1.};a=readout(m,av,True)
  assert np.array_equal(a,[1,0,0,0]) and m=={mask:1.}
 tests.append(dict(case='vacuity_returns_Pooled_without_changing_evidence',frames=8,status='passed'))
 # Independent unnormalized ER formula, including all focal intersections.
 worst=0.
 for _ in range(250):
  betas=[{1:.2,3:.3,15:.5},{2:.15,6:.2,15:.65}];rs=rng.uniform(.1,.99,2);m,K,R,active=combine(betas,rs,[1]*4)
  raw={}
  for A in range(1,16):
   z=.5*(1-rs[1])*betas[0].get(A,0)+.5*(1-rs[0])*betas[1].get(A,0)
   z+=.25*sum(x*y for b,x in betas[0].items() for c,y in betas[1].items() if b&c==A)
   if z>0:raw[A]=z
  Z=sum(raw.values());err=max(abs(m.get(A,0)-raw.get(A,0)/Z) for A in range(1,16));worst=max(worst,err);assert err<1e-12
 tests.append(dict(case='actual_ER_equals_independent_formula',replicates=250,max_error=worst))
 m,*_=combine([{1:1},{2:1}],[0,0],[1]*4);assert m=={15:1.} and readout(m,[1]*4)[0]==1
 assert max(0,1-np.sqrt(np.log(80)/4))==0
 tests.append(dict(case='zero_reliability_policy_and_old_n2_collapse',status='passed'))
 for n in [0,1,3,30]:
  for tau in [.01,.1,1]:
   m=consonant([.1,.13,.15,.2],n,[1]*4,tau);assert abs(sum(m.values())-1)<1e-12
   a=readout(m,[1]*4);assert a.min()>=0 and abs(a.sum()-1)<1e-12
 tests.append(dict(case='finite_scale_valid_consonant_masses',status='passed'))
 P0=np.array([.7,.2,.1]);experts=np.array([P0,[.8,.15,.05],[.6,.25,.15],[.9,.08,.02]])
 anchor=readout({15:1},[1]*4)@experts;assert np.array_equal(anchor,P0)
 assert np.sum((experts[1:].mean(0)-P0)**2)>0
 tests.append(dict(case='previous_counterexample_corrected',anchor_excess_Brier=float(np.sum((anchor-P0)**2))))
 q,p,v=aj(np.array([10.,20.,45.]),np.array([0,2,0]),np.array([1.,1.,1.]),np.array([15.,30.,60.]))
 assert q[0,1]==0 and q[1,1]==0 and not v[2]
 tests.append(dict(case='zero_events_retained_unsupported_tail_identified',status='passed'))
 H=8;edges=np.arange(1,H+1)*30.;curves=recurse(rng.dirichlet([10,1,1],size=(4,H)));alpha=np.array([.1,.2,.3,.4]);P=np.einsum('c,chk->hk',alpha,curves)
 assert abs(P.sum(1)-1).max()<1e-12 and np.diff(P[:,1:],axis=0).min()>-1e-12
 h=np.array([227.]);t=np.array([111.2]);event=np.array([1]);actual=losses(primitive(P[None,:,1:],edges),h,t,event)[0][0]
 cuts=np.unique(np.r_[0,h,edges[edges<h[0]],t]);score=np.zeros(3)
 for a,b in zip(cuts[:-1],cuts[1:]):
  mid=(a+b)/2;ix=np.searchsorted(edges,mid,side='right')-1;pp=np.array([1.,0.,0.]) if ix<0 else P[ix];yy=np.eye(3)[0 if mid<t[0] else 1];score+=(b-a)*(pp-yy)**2
 score/=h[0];err=float(abs(actual[:3]-score).max());assert err<1e-12
 tests.append(dict(case='complete_curve_integral_independent_check',max_error=err))
 Q=rng.dirichlet([10,1,1],size=(3,H));cap=np.array([250,250,60]);time=np.array([40,90,60]);ev=np.array([1,2,0]);num,den=conditional_losses(Q,edges,cap,time,ev)
 for i in range(3):
  total=0.;count=0
  for j,b in enumerate(edges):
   if time[i]>j*30 and cap[i]>=b:
    y=ev[i] if ev[i]>0 and time[i]<=b else 0;total+=np.sum((Q[i,j]-np.eye(3)[y])**2);count+=1
  assert abs(num[i]-total)<1e-12 and den[i]==count
 tests.append(dict(case='conditional_objective_fixed_eligibility',status='passed'))
 js(out,dict(status='passed',tests=tests));print('SELFTEST PASSED',len(tests),flush=True)
