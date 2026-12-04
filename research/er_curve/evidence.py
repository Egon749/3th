"""Four ACTION candidates, actual ER focal intersections; no outcome-probability product."""
from collections import defaultdict
import numpy as np
BITS=np.array([1,2,4,8]);PHI=16

def consonant(loss,n,available,tau=1.):
 available=np.asarray(available,bool);theta=int(BITS[available].sum());assert theta&1 and n>=0 and tau>0
 if n==0:return {theta:1.}
 L=np.asarray(loss)[available];assert np.isfinite(L).all() and L.min()>-1e-12
 eps=tau*np.sqrt(np.log(2*len(L)/.05)/(2*n));regret=L-L.min();pi=eps/(eps+regret)
 levels=np.unique(np.r_[0.,pi]);m={}
 for lo,hi in zip(levels[:-1],levels[1:]):
  focal=int(BITS[available][pi>=hi].sum());m[focal]=m.get(focal,0.)+float(hi-lo)
 assert abs(sum(m.values())-1)<1e-12;return m

def readout(m,available,anchor=True):
 theta=int(BITS[np.asarray(available,bool)].sum());assert theta&1
 alpha=np.zeros(4)
 for focal,value in m.items():
  assert 0<focal<PHI and (focal&theta)==focal
  ids=np.flatnonzero(BITS&focal)
  if anchor and focal==theta:alpha[0]+=value
  else:alpha[ids]+=value/len(ids)
 assert alpha.min()>-1e-12 and abs(alpha.sum()-1)<1e-12;return alpha

def combine(betas,rs,available):
 theta=int(BITS[np.asarray(available,bool)].sum());raw={PHI:1.};active=0
 for beta,r in zip(betas,rs):
  assert 0<=r<=1
  if r==0 or (len(beta)==1 and beta.get(theta)==1.):continue
  eta=.5/(1.5-r);m={b:eta*v for b,v in beta.items()};m[PHI]=1-eta;out=defaultdict(float)
  for b,mb in raw.items():
   for c,mc in m.items():out[c if b==PHI else b if c==PHI else b&c]+=mb*mc
  raw=dict(out);active+=1
 if active==0:return {theta:1.},0.,1.,0
 K=raw.get(0,0.);R=raw.get(PHI,0.);Z=1-K-R
 if Z<=0:raise ValueError(f'Undefined ER normalization K={K} R={R}')
 result={b:v/Z for b,v in raw.items() if 0<b<PHI};assert abs(sum(result.values())-1)<1e-12
 return result,K,R,active
