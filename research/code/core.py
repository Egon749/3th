"""Portable fixed-leaf parameter readout and native prediction. Rates are per day."""
import json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import expit, logit, xlogy
from scipy.sparse import csr_matrix
from numpy.polynomial import Polynomial as Poly

METHODS=['Recent','Pooled','Fixed','Evidence_param']
STATES=['S','D','R','joint']

def savejson(path,obj):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def csv(path,rows):
    pd.DataFrame(rows).to_csv(path,index=False,float_format='%.17g')

def loadnp(path):
    with np.load(path,allow_pickle=False) as z:return {k:z[k] for k in z.files}

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()

def logR(lam,E,d):
    d=np.asarray(d,float);lam=np.asarray(lam,float)
    if E==0:
        if d.sum():raise ValueError('Event with zero exposure')
        return 0.
    positive=d>0
    if np.any(lam[positive]<=0):return -np.inf
    value=-E*lam.sum()+d.sum()
    if positive.any():value+=np.sum(d[positive]*np.log(lam[positive]/(d[positive]/E)))
    return float(min(0.,value))

def continuous(Eo,do,En,dn,r,check_scan=False):
    """Global numerical 1-D variational solve: enumerate H'' roots, all H' roots, endpoints.
    No concavity assumption and no fixed-point iteration as a solver.
    """
    do=np.asarray(do,float);dn=np.asarray(dn,float)
    if min(Eo,En)<0 or (Eo==0 and do.sum()) or (En==0 and dn.sum()):raise ValueError('Invalid exposure/events')
    if Eo+En==0:return dict(lam=np.full(2,np.nan),a=np.nan,J=np.nan,roots=0,critical=0,self_error=0.,scan_gap=0.,kind='unidentified')
    if En==0:return dict(lam=do/Eo,a=r,J=0.,roots=0,critical=0,self_error=0.,scan_gap=0.,kind='old_only')
    if Eo==0 or r==0:return dict(lam=dn/En,a=r,J=0.,roots=0,critical=0,self_error=0.,scan_gap=0.,kind='recent_only')
    if r==1:return dict(lam=(do+dn)/(Eo+En),a=1.,J=logR((do+dn)/(Eo+En),Eo,do)+logR((do+dn)/(Eo+En),En,dn),roots=0,critical=0,self_error=0.,scan_gap=0.,kind='pooled')
    def lam(a):return (dn+a*do)/(En+a*Eo)
    def objective(a):
        t=lam(a);u=logR(t,Eo,do);v=logR(t,En,dn)
        return v+np.logaddexp(np.log1p(-r),np.log(r)+u)
    def hp(a):return logR(lam(a),Eo,do)-logit(a)+logit(r)
    def H(a):
        u=logR(lam(a),Eo,do);v=logR(lam(a),En,dn)
        return v+(a*u if a else 0.)-xlogy(a,a/r)-xlogy(1-a,(1-a)/(1-r))
    if (do+dn).sum()==0:
        return dict(lam=np.zeros(2),a=r,J=0.,roots=0,critical=0,self_error=0.,scan_gap=0.,kind='zero_events')
    # Positive denominator cleared polynomial of H'', degree at most four.
    t=Eo/En;active=(do+dn)>0;c=[Poly([dn[k],do[k]]) for k in np.flatnonzero(active)]
    delta=(do-dn*t)[active];prod=Poly([1.])
    for q in c:prod*=q
    poly=-(Poly([1.,t])**2)*prod
    for k in range(len(c)):
        term=Poly([1.])
        for j,q in enumerate(c):
            if j!=k:term*=q
        poly+=Poly([0.,1.,-1.])*delta[k]**2*term
    co=poly.coef;co=co/np.max(np.abs(co))
    crit=sorted(float(z.real) for z in Poly(co).roots() if abs(z.imag)<1e-8*(1+abs(z.real)) and 1e-290<z.real<r)
    cuts=np.unique([1e-290,*crit,r]);roots=[]
    for a,b in zip(cuts[:-1],cuts[1:]):
        fa,fb=hp(a),hp(b)
        if np.isfinite(fa) and abs(fa)<1e-10:roots.append(a)
        if np.isfinite(fb) and abs(fb)<1e-10:roots.append(b)
        if fa*fb<0 and abs(fa)>1e-10 and abs(fb)>1e-10:
            z=brentq(lambda z:hp(expit(z)),logit(a),logit(b),xtol=1e-12,rtol=1e-14)
            roots.append(float(expit(z)))
    cand=np.unique([0.,r,*roots]);hv=np.array([H(a) for a in cand]);a=float(cand[np.argmax(hv)])
    theta=lam(a);u=logR(theta,Eo,do);effective=float(expit(logit(r)+u))
    j=objective(a);self_error=abs(a-effective)
    if self_error>1e-7:raise AssertionError(('stationarity',Eo,do,En,dn,a,effective,cand,hv))
    gap=0.
    if check_scan:
        scans=np.unique(np.r_[np.linspace(0,r,1001),expit(np.linspace(-50,logit(r),1001))])
        gap=max(objective(v) for v in scans)-j
        if gap>1e-9:raise AssertionError(('global scan',gap,Eo,do,En,dn))
    return dict(lam=theta,a=a,J=float(j),roots=len(roots),critical=len(crit),self_error=self_error,scan_gap=gap,kind='continuous')

def route_metadata(X,meta,locations,offset=0):
    result=np.empty((len(X),len(meta['trees'])),np.int32)
    local={(int(t),int(n)):i+offset for i,(t,n) in enumerate(locations)}
    for ti,tree in enumerate(meta['trees']):
        def visit(ni,idx):
            node=tree[ni]
            if 'curve_index' in node:result[idx,ti]=local[(ti,ni)];return
            x=X[idx,node['feature']];left=(x<=node['threshold'])|(np.isnan(x)&node['missing_left'])
            if left.any():visit(node['left'],idx[left])
            if (~left).any():visit(node['right'],idx[~left])
        visit(0,np.arange(len(X)))
    return result

def routing_matrix(routes,nleaves):
    n,t=routes.shape
    return csr_matrix((np.full(n*t,1/t),(np.repeat(np.arange(n),t),routes.ravel())),shape=(n,nleaves))

def step(values,grid,times):
    ix=np.searchsorted(grid,times,side='right')-1
    out=values[:,np.maximum(ix,0)].copy();out[:,ix<0]=[1.,0.,0.]
    return out

def leaf_predict(model,method,times):
    times=np.asarray(times,float);ref=step(model['reference'],model['edges'],times)
    if method=='B-grid':return ref
    rates=model['rates'][METHODS.index(method)];n,H,_=rates.shape
    tau=model['tau'];fallback=model['fallback'];edges=model['edges'];left=np.r_[0.,edges[:-1]]
    dt=np.clip(tau[:,None]-left[None,:],0,30)
    total=rates.sum(-1);surv=np.exp(-total*dt)
    pk=np.divide(rates,total[...,None],out=np.zeros_like(rates),where=total[...,None]>0)*(-np.expm1(-total*dt))[...,None]
    s0=np.cumprod(np.c_[np.ones(n),surv],axis=1)
    f0=np.concatenate([np.zeros((n,1,2)),np.cumsum(s0[:,:-1,None]*pk,axis=1)],axis=1)
    ix=np.minimum(np.searchsorted(edges,times,side='left'),H-1)
    duration=np.maximum(0,np.minimum(times[None,:],tau[:,None])-left[ix][None,:])
    la=rates[:,ix];lt=la.sum(-1);decay=np.exp(-lt*duration)
    out=np.empty((n,len(times),3));out[:,:,0]=s0[:,ix]*decay
    out[:,:,1:]=f0[:,ix]+s0[:,ix,None]*np.divide(la,lt[...,None],out=np.zeros_like(la),where=lt[...,None]>0)*(-np.expm1(-lt*duration))[...,None]
    # Common conditional B-grid continuation; jump exactly at tau is in B(tau).
    rt=np.maximum(np.searchsorted(edges,tau,side='right')-1,0)
    bt=model['reference'][np.arange(n),rt].copy();bt[tau<edges[0]]=[1.,0.,0.]
    end=np.c_[s0[:,-1],f0[:,-1]]
    valid=~fallback
    for k in range(3):
        continued=end[:,k,None]+np.divide(end[:,0],bt[:,0],out=np.zeros(n),where=valid)[:,None]*(ref[:,:,k]-bt[:,k,None])
        out[:,:,k]=np.where(times[None,:]>tau[:,None],continued,out[:,:,k])
    out[fallback]=ref[fallback]
    return out
