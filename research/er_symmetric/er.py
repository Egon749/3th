"""ER rule on a SOURCE/ACTION frame, with explicit focal-set intersections.

N=1, O=2, A=4. Phi=8 is a bookkeeping residual (identity for intersection),
not physical ignorance Theta. Evidence masses on Theta retain their identity.
"""
import numpy as np
from collections import defaultdict
N,O,A,PHI=1,2,4,8

def consonant(loss, n, available, delta=.05):
    available=np.asarray(available,bool);bits=np.array([N,O,A]);theta=int(bits[available].sum())
    assert theta and n>=0
    if n==0:return {theta:1.}
    loss=np.asarray(loss,float)[available];assert np.isfinite(loss).all() and (loss>=-1e-12).all()
    eps=np.sqrt(np.log(2*len(loss)/delta)/(2*n));regret=loss-loss.min();pi=eps/(eps+regret)
    levels=np.unique(np.r_[0.,pi]);mass={}
    for low,hi in zip(levels[:-1],levels[1:]):
        focal=int(bits[available][pi>=hi].sum());mass[focal]=mass.get(focal,0.)+float(hi-low)
    assert abs(sum(mass.values())-1)<1e-12
    return mass

def readout(mass):
    """Symmetric within-focal-set allocation; no ancestor privilege."""
    alpha=np.zeros(3)
    for focal,value in mass.items():
        assert focal>0 and focal<PHI and value>=-1e-14
        ids=[j for j,b in enumerate([N,O,A]) if focal&b]
        for j in ids:alpha[j]+=value/len(ids)
    assert np.all(alpha>=-1e-12) and abs(alpha.sum()-1)<1e-12
    return alpha

def combine(betas,reliabilities,available,weights=(.5,.5)):
    theta=int(np.array([N,O,A])[np.asarray(available,bool)].sum());assert theta
    raw={PHI:1.};active=0
    for beta,r,w in zip(betas,reliabilities,weights):
        assert 0<=r<=1 and 0<w<=1
        # Explicit model policy: no information / zero reliability is omitted.
        if r==0 or (len(beta)==1 and beta.get(theta)==1.):continue
        eta=w/(1+w-r);mass={f:eta*v for f,v in beta.items()};mass[PHI]=1-eta
        out=defaultdict(float)
        for b,mb in raw.items():
            for c,mc in mass.items():
                intersection=c if b==PHI else b if c==PHI else b&c
                out[intersection]+=mb*mc
        raw=dict(out);active+=1
    if active==0:return {theta:1.},0.,1.,0
    conflict=raw.get(0,0.);residual=raw.get(PHI,0.);den=1-conflict-residual
    if den<=0:raise ValueError(f'Undefined ER normalization: conflict={conflict}, residual={residual}')
    result={f:v/den for f,v in raw.items() if 0<f<PHI}
    assert abs(sum(result.values())-1)<1e-12 and min(result.values())>=0
    return result,float(conflict),float(residual),active

def recurse(q):
    q=np.asarray(q,float);out=np.full_like(q,np.nan);state=np.array([1.,0.,0.])
    for h,transition in enumerate(q):
        if not np.isfinite(transition).all():break
        assert transition.min()>-1e-12 and abs(transition.sum()-1)<1e-12
        state=np.r_[state[0]*transition[0],state[1:]+state[0]*transition[1:]];out[h]=state
    return out

def weighted_aj(t,j,w,edges):
    """Exact event risk sets; grid mapping is AFTER AJ jumps, never before."""
    H=len(edges);q=np.full((H,3),np.nan);p=np.zeros((H,3));p[:,0]=1
    if len(t)==0:return q,p,np.zeros(H,bool)
    t=np.asarray(t);j=np.asarray(j);w=np.asarray(w);assert (t>0).all() and (w>0).all()
    tt,ix=np.unique(t,return_inverse=True);risk=np.cumsum(np.bincount(ix,weights=w)[::-1])[::-1]
    d=np.column_stack([np.bincount(ix,weights=w*(j==k),minlength=len(tt)) for k in [1,2]])
    frac=d.sum(1)/risk;assert frac.max()<=1+1e-12
    before=np.r_[1.,np.cumprod(np.maximum(0,1-frac))[:-1]]
    F=np.cumsum(before[:,None]*d/risk[:,None],axis=0)
    at=np.searchsorted(tt,edges,side='right')-1;valid=at>=0;p[valid,1:]=F[at[valid]];p[:,0]=1-p[:,1:].sum(1)
    prev=np.vstack([[1.,0.,0.],p[:-1]]);support=(edges<=t.max())&(prev[:,0]>1e-14)
    q[support,1:]=(p[support,1:]-prev[support,1:])/prev[support,0,None]
    q[support,0]=1-q[support,1:].sum(1)
    assert np.nanmin(q)>=-1e-12 if support.any() else True
    return q,p,support
