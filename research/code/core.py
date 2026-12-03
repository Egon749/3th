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

def leaf_predict(model,method,times,phase=None):
    """Leaf CIFs at times. Seasonal models need the landmark phase (0=January ... 11=December)."""
    times=np.asarray(times,float);ref=step(model['reference'],model['edges'],times)
    if method=='B-grid':return ref
    rates=model['rates'][METHODS.index(method)];n,H,_=rates.shape
    if 'season' in model:
        if phase is None:raise ValueError('Seasonal model: landmark phase required')
        rates=rates*model['season'][int(phase)][None]
    if rates.shape[-1]==3:rates=np.stack([rates[...,0]+rates[...,2],rates[...,1]],-1)  # D_other+D_trade, R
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


# ---------------------------------------------------------------------------------------------
# Step 2 variants. Nothing above this line changes behaviour for models without 'season'.

def landmark_phase(dates):
    """Calendar month of the landmark, 0=January ... 11=December (Asia/Shanghai local date)."""
    t=pd.to_datetime(pd.Series(dates))
    if getattr(t.dt,'tz',None) is not None:t=t.dt.tz_convert('Asia/Shanghai')
    return (t.dt.month-1).to_numpy(np.int64)

def calendar_map(edges):
    """Calendar month (0-11) of the midpoint of each 30-day interval, for a landmark on the 15th of each month."""
    mid=np.asarray(edges,float)-15
    return np.array([[(pd.Timestamp(2001,m+1,15)+pd.Timedelta(days=float(x))).month-1 for x in mid] for m in range(12)])

def row_predict(model,method,W,times,phases=None):
    """Routed row CIFs (rows x times x 3); seasonal models use each row's landmark phase."""
    times=np.asarray(times,float);n,N=W.shape
    if 'season' not in model or method not in METHODS:
        l=leaf_predict(model,method,times);return (W@l.reshape(len(l),-1)).reshape(n,len(times),3)
    out=np.empty((n,len(times),3));doy=str(model.get('season_phase',''))=='doy'
    for m in np.unique(phases):
        idx=np.flatnonzero(phases==m)
        if doy:  # day-of-year models: only the leaves these rows reach
            Wm=W[idx];used=np.unique(Wm.indices);l=leaf_predict(submodel(model,used),method,times,int(m))
            out[idx]=(Wm[:,used]@l.reshape(len(used),-1)).reshape(len(idx),len(times),3);continue
        l=leaf_predict(model,method,times,int(m))
        out[idx]=(W[idx]@l.reshape(N,-1)).reshape(len(idx),len(times),3)
    return out

def seasonal_profile(times,events,weights,phases,edges,floor=0.01,iters=2000,tol=1e-13):
    """Poisson model lambda_k(h,c) = alpha_k(h) * s_k(c): duration interval h, calendar month c of the interval.
    Fitted by alternating exact updates on company-weighted training weeks. s_k is normalised to an
    exposure-weighted mean of 1 and floored at `floor` (pre-specified 1%). Returns g[phase,h,k]=s_k(c(phase,h))."""
    t=np.asarray(times,float);e=np.asarray(events,int);w=np.asarray(weights,float);ph=np.asarray(phases,int)
    edges=np.asarray(edges,float);H=len(edges);left=edges-30;cmap=calendar_map(edges)
    expo=np.clip(np.minimum(t[:,None],edges[None,:])-left[None,:],0,30)*w[:,None]
    E=np.zeros((H,12));np.add.at(E.T,ph,expo)
    hix=np.ceil(t/30).astype(int)-1;ok=(e>0)&(hix<H)
    D=np.zeros((H,12,2));np.add.at(D,(hix[ok],ph[ok],e[ok]-1),w[ok])
    C=np.zeros((H*12,12));C[np.arange(H*12),cmap.T.ravel()]=1  # (h,m) cell -> calendar month
    s=np.ones((2,12));alpha=np.zeros((H,2));total=E.sum()
    for k in range(2):
        Dk=D[:,:,k]
        if Dk.sum()==0:continue
        for it in range(iters):
            g=s[k][cmap.T]                                         # H x 12
            alpha[:,k]=np.divide(Dk.sum(1),(E*g).sum(1),out=np.zeros(H),where=(E*g).sum(1)>0)
            num=C.T@Dk.ravel();den=C.T@(E*alpha[:,k,None]).ravel()
            new=np.divide(num,den,out=np.ones(12),where=den>0)
            scale=(E*new[cmap.T]).sum()/total;new/=scale;alpha[:,k]*=scale
            done=np.max(np.abs(new-s[k]))<tol;s[k]=new
            if done:break
    s=np.maximum(s,floor)
    g=np.stack([s[k][cmap] for k in range(2)],-1)                 # 12 x H x 2
    return g,s,alpha

def logR_vec(lam,E,d):
    """Relative Poisson log-likelihood with cause-specific exposures; equals logR when E is common."""
    lam=np.asarray(lam,float);E=np.asarray(E,float);d=np.asarray(d,float)
    if np.any((E==0)&(d>0)):raise ValueError('Event with zero exposure')
    positive=d>0
    if np.any(lam[positive]<=0):return -np.inf
    value=float(-(E*lam).sum()+d.sum())
    if positive.any():value+=float(np.sum(d[positive]*np.log(lam[positive]*E[positive]/d[positive])))
    return min(0.,value)

def interval_objective(lam,Eo,do,En,dn,r):
    return logR_vec(lam,En,dn)+np.logaddexp(np.log1p(-r),np.log(r)+logR_vec(lam,Eo,do))

def continuous_vec(Eo,do,En,dn,r,check_scan=False):
    """continuous() with cause-specific exposures (seasonal or shifted sources). Same global method:
    enumerate the real roots of the cleared H'' numerator (degree <= 6), bracket every root of H',
    compare H at all stationary points and both endpoints."""
    Eo=np.asarray(Eo,float);En=np.asarray(En,float);do=np.asarray(do,float);dn=np.asarray(dn,float)
    for E_,d_ in [(Eo,do),(En,dn)]:
        if np.any(E_<0) or np.any((E_==0)&(d_>0)):raise ValueError('Invalid exposure/events')
        assert (E_>0).all() or (E_==0).all(),'cause-specific exposures must share their zero pattern'
    if Eo.sum()+En.sum()==0:return dict(lam=np.full(len(do),np.nan),a=np.nan,J=np.nan,roots=0,critical=0,self_error=0.,scan_gap=0.,kind='unidentified')
    if En.sum()==0:return dict(lam=do/Eo,a=r,J=0.,roots=0,critical=0,self_error=0.,scan_gap=0.,kind='old_only')
    if Eo.sum()==0 or r==0:return dict(lam=dn/En,a=r,J=0.,roots=0,critical=0,self_error=0.,scan_gap=0.,kind='recent_only')
    if r==1:
        lp=(do+dn)/(Eo+En);return dict(lam=lp,a=1.,J=logR_vec(lp,Eo,do)+logR_vec(lp,En,dn),roots=0,critical=0,self_error=0.,scan_gap=0.,kind='pooled')
    if (do+dn).sum()==0:return dict(lam=np.zeros(len(do)),a=r,J=0.,roots=0,critical=0,self_error=0.,scan_gap=0.,kind='zero_events')
    def lam(a):return (dn+a*do)/(En+a*Eo)
    def objective(a):return interval_objective(lam(a),Eo,do,En,dn,r)
    def hp(a):return logR_vec(lam(a),Eo,do)-logit(a)+logit(r)
    def H(a):
        u=logR_vec(lam(a),Eo,do);v=logR_vec(lam(a),En,dn)
        return v+(a*u if a else 0.)-xlogy(a,a/r)-xlogy(1-a,(1-a)/(1-r))
    c=max(Eo.max(),En.max());eo,en=Eo/c,En/c                       # roots invariant to common exposure scale
    active=np.flatnonzero((do+dn)>0);F=[Poly([dn[k],do[k]])*Poly([en[k],eo[k]])**2 for k in active]
    delta=[do[k]*en[k]-dn[k]*eo[k] for k in active];prod=Poly([1.])
    for q in F:prod*=q
    poly=-prod
    for i in range(len(F)):
        term=Poly([1.])
        for j,q in enumerate(F):
            if j!=i:term*=q
        poly+=Poly([0.,1.,-1.])*delta[i]**2*term
    co=poly.coef;co=co/np.max(np.abs(co))
    crit=sorted(float(z.real) for z in Poly(co).roots() if abs(z.imag)<1e-8*(1+abs(z.real)) and 1e-290<z.real<r)
    cuts=np.unique([1e-290,*crit,r]);roots=[]
    for a,b in zip(cuts[:-1],cuts[1:]):
        fa,fb=hp(a),hp(b)
        if np.isfinite(fa) and abs(fa)<1e-10:roots.append(a)
        if np.isfinite(fb) and abs(fb)<1e-10:roots.append(b)
        if fa*fb<0 and abs(fa)>1e-10 and abs(fb)>1e-10:
            z=brentq(lambda z:hp(expit(z)),logit(a),logit(b),xtol=1e-12,rtol=1e-14);roots.append(float(expit(z)))
    cand=np.unique([0.,r,*roots]);hv=np.array([H(a) for a in cand]);a=float(cand[np.argmax(hv)])
    theta=lam(a);u=logR_vec(theta,Eo,do);effective=float(expit(logit(r)+u));j=objective(a);self_error=abs(a-effective)
    if self_error>1e-7:raise AssertionError(('stationarity',Eo,do,En,dn,a,effective,cand,hv))
    gap=0.
    if check_scan:
        scans=np.unique(np.r_[np.linspace(0,r,1001),expit(np.linspace(-50,logit(r),1001))])
        gap=max(objective(v) for v in scans)-j
        if gap>1e-9:raise AssertionError(('global scan',gap,Eo,do,En,dn))
    return dict(lam=theta,a=a,J=float(j),roots=len(roots),critical=len(crit),self_error=self_error,scan_gap=gap,kind='continuous')

def _logR_rows(lam,E,d):
    """Vectorised logR_vec over leading axes; last axis = cause."""
    pos=d>0;safe=np.where(pos,lam*E,1.);dd=np.where(pos,d,1.)
    bad=np.any(pos&(lam<=0),axis=-1)
    value=-(E*lam).sum(-1)+d.sum(-1)+np.where(pos,d*np.log(np.where(safe>0,safe,1.)/dd),0.).sum(-1)
    return np.where(bad,-np.inf,np.minimum(0.,value))

def leaf_objective(lam,Eo,do,En,dn,r):
    """One compatibility switch per leaf: sum_h v_h + log((1-r) + r exp(sum_h u_h)). Arrays are (H,2)."""
    return float(_logR_rows(lam,En,dn).sum()+np.logaddexp(np.log1p(-r),np.log(r)+_logR_rows(lam,Eo,do).sum()))

def leaf_evidence(Eo,do,En,dn,r,scan=4001,check=2001):
    """Leaf-level parameter evidence. Every supported interval h keeps its own rate
    lam_h(a)=(dn_h+a do_h)/(En_h+a Eo_h); one a per leaf solves a = expit(logit r + sum_h u_h(lam_h(a))).
    H(a)=sum_h v_h + a sum_h u_h - KL(a||r) is maximised globally over [0,r]: H' is bracketed on a dense
    logit/linear grid, refined by brentq, endpoints included; an independent dense scan of the
    leaf objective then confirms the global maximum."""
    Eo=np.asarray(Eo,float);En=np.asarray(En,float);do=np.asarray(do,float);dn=np.asarray(dn,float)
    assert Eo.shape==do.shape==En.shape==dn.shape and Eo.ndim==2 and (En>0).all()
    base=dict(roots=0,self_error=0.,scan_gap=0.)
    if r==0 or Eo.sum()==0:return dict(lam=dn/En,a=float(r),J=0.,kind='recent_only',**base)
    if r==1:lp=(do+dn)/(Eo+En);return dict(lam=lp,a=1.,J=leaf_objective(lp,Eo,do,En,dn,r),kind='pooled',**base)
    if (do+dn).sum()==0:return dict(lam=np.zeros_like(En),a=float(r),J=0.,kind='zero_events',**base)
    def lam(a):
        a=np.asarray(a,float)[...,None,None];return (dn+a*do)/(En+a*Eo)
    def UV(a):
        l=lam(a);return _logR_rows(l,Eo,do).sum(-1),_logR_rows(l,En,dn).sum(-1)
    def hp(a):
        U,_=UV(np.atleast_1d(a));return float(U[0]-logit(a)+logit(r))
    def Hval(a):
        a=np.atleast_1d(np.asarray(a,float));U,V=UV(a)
        return V+np.where(a>0,a*np.where(np.isfinite(U),U,0.),0.)-xlogy(a,a/r)-xlogy(1-a,(1-a)/(1-r))
    grid=np.unique(np.r_[expit(np.linspace(-60,logit(r),scan)),np.linspace(0,r,scan)[1:-1]])
    U,_=UV(grid);g=U-logit(grid)+logit(r);roots=[]
    for i in np.flatnonzero(np.sign(g[:-1])*np.sign(g[1:])<0):
        z=brentq(lambda z:hp(expit(z)),logit(grid[i]),logit(grid[i+1]),xtol=1e-12,rtol=1e-14);roots.append(float(expit(z)))
    roots+=list(grid[np.abs(g)<1e-12])
    cand=np.unique([0.,float(r),*roots]);hv=Hval(cand);a=float(cand[np.argmax(hv)])
    theta=lam(a);u=float(_logR_rows(theta,Eo,do).sum());effective=float(expit(logit(r)+u)) if np.isfinite(u) else 0.
    J=leaf_objective(theta,Eo,do,En,dn,r);self_error=abs(a-effective)
    if self_error>1e-7:raise AssertionError(('leaf stationarity',a,effective,cand,hv))
    check_grid=np.unique(np.r_[np.linspace(0,r,check),expit(np.linspace(-55,logit(r),check)+1e-3)])
    lc=lam(check_grid);Jc=_logR_rows(lc,En,dn).sum(-1)+np.logaddexp(np.log1p(-r),np.log(r)+_logR_rows(lc,Eo,do).sum(-1))
    gap=float(np.max(Jc))-J
    if gap>1e-9:raise AssertionError(('leaf global scan',gap))
    return dict(lam=theta,a=a,J=J,roots=len(roots),self_error=self_error,scan_gap=float(gap),kind='leaf')

def common_rate_ratio(do,Eo,dn,En):
    """Poisson MLE of one recent/old rate ratio over strata with stratum-specific baselines:
    sum dn = sum (do+dn) psi En/(psi En+Eo), strata with both exposures positive."""
    do,Eo,dn,En=(np.asarray(x,float).ravel() for x in (do,Eo,dn,En));m=(Eo>0)&(En>0)&((do+dn)>0)
    do,Eo,dn,En=do[m],Eo[m],dn[m],En[m]
    if dn.sum()==0 or do.sum()==0:return np.nan
    f=lambda z:dn.sum()-((do+dn)*np.exp(z)*En/(np.exp(z)*En+Eo)).sum()
    return float(np.exp(brentq(f,-30,30,xtol=1e-14)))


# ---------------------------------------------------------------------------------------------
# Step 3: exact calendar season. Profiles live on 24 half-month calendar bins (1-15, 16-end of each month).
# A row with landmark day-of-year p has hazard theta_k(h) * profile_k(bin(p+u)) at time u since landmark;
# exposures are integrated exactly by day, and each 30-day interval uses the exact average over its own
# calendar days (cumulative hazard exact at every interval edge). Phase = landmark day of year (0-364).

def halfmonth_of_doy():
    d=pd.date_range('2001-01-01','2001-12-31');return (2*(d.month-1)+(d.day>15)).to_numpy()

def landmark_doy(dates):
    """Day of year 0-364 of the landmark (Asia/Shanghai local date); 29 February counts as 28 February."""
    t=pd.to_datetime(pd.Series(dates))
    if getattr(t.dt,'tz',None) is not None:t=t.dt.tz_convert('Asia/Shanghai')
    day=t.dt.day.where(~((t.dt.month==2)&(t.dt.day==29)),28)
    return (pd.to_datetime(dict(year=np.full(len(t),2001),month=t.dt.month,day=day)).dt.dayofyear-1).to_numpy(np.int64)

def season_phase(model,landmarks):
    """Phase index a seasonal model expects for each landmark; None for non-seasonal models."""
    if 'season' not in model:return None
    return landmark_doy(landmarks) if str(model.get('season_phase','month'))=='doy' else landmark_phase(landmarks)

def calendar_integrals(profiles,days):
    """V[k,p,d] = profile_k(half-month of day p+d); Q[k,p,x] = exact integral over [0,x] at integer x."""
    hb=halfmonth_of_doy();idx=(np.arange(365)[:,None]+np.arange(days)[None,:])%365
    V=np.asarray(profiles,float)[:,hb[idx]]
    Q=np.concatenate([np.zeros(V.shape[:2]+(1,)),np.cumsum(V,axis=-1)],axis=-1)
    return Q,V

def integral_at(Q,V,p,x):
    """Exact profile integral over [0,x] days from landmark phase p; p and x broadcast; returns (...,K)."""
    ix=np.minimum(np.floor(x).astype(np.int64),V.shape[-1]-1);fr=x-ix
    return np.moveaxis(Q[:,p,ix]+fr*V[:,p,ix],0,-1)

def submodel(model,leaves):
    """Model restricted to the given leaves (prediction arrays only), for routed subsets of rows."""
    sub={k:model[k] for k in ('edges','season','season_phase') if k in model}
    sub.update(rates=model['rates'][:,leaves],tau=model['tau'][leaves],fallback=model['fallback'][leaves],reference=model['reference'][leaves]);return sub

def season_table(Q,edges):
    """g[p,h,k]: exact average of profile_k over the calendar days of interval h for landmark phase p."""
    e=np.asarray(edges,float).astype(np.int64);return np.moveaxis((Q[:,:,e]-Q[:,:,e-30])/30.,0,-1)

def effective_exposure(tt,w,p,edges,tau,Q,V):
    """Sum_i w_i * integral of profile_k over interval h intersected with [0,min(t_i,tau)] -> (H,K)."""
    left=np.asarray(edges,float)-30;right=np.maximum(np.minimum(edges,tau),left)
    if len(tt)==0:return np.zeros((len(left),Q.shape[0]))
    x=np.clip(np.asarray(tt,float)[:,None],left[None,:],right[None,:]);P=np.broadcast_to(np.asarray(p)[:,None],x.shape)
    val=integral_at(Q,V,P,x)-integral_at(Q,V,P,np.broadcast_to(left[None,:],x.shape))
    return np.einsum('i,ihk->hk',np.asarray(w,float),val)

def halfmonth_tables(times,causes,weights,phases,edges,K):
    """Exposure E[h,b] and events D[h,b,k] by 30-day interval h and calendar half-month b (exact by day)."""
    t=np.asarray(times,float);c=np.asarray(causes,int);w=np.asarray(weights,float);ph=np.asarray(phases,int)
    edges=np.asarray(edges,float);H=len(edges);days=int(edges[-1]);hb=halfmonth_of_doy();left=edges-30
    E=np.zeros((H,24));D=np.zeros((H,24,K))
    for p in np.unique(ph):
        r=np.flatnonzero(ph==p);seq=hb[(p+np.arange(days))%365]
        C=np.zeros((days+1,24));C[1:]=np.cumsum(np.eye(24)[seq],axis=0)
        x=np.clip(t[r][:,None],left[None,:],edges[None,:]);ix=np.minimum(np.floor(x).astype(np.int64),days-1);fr=x-ix
        at=lambda ix,fr:C[ix]+fr[...,None]*np.eye(24)[seq[ix]]
        lx=left.astype(np.int64);val=at(ix,fr)-C[lx][None]
        E+=np.einsum('i,ihb->hb',w[r],val)
    hix=np.ceil(t/30).astype(int)-1;ok=(c>0)&(hix<H)
    b=hb[(ph[ok]+np.floor(t[ok]).astype(np.int64))%365];np.add.at(D,(hix[ok],b,c[ok]-1),w[ok])
    return E,D

def ipf_profile(E,D,iters=5000,tol=1e-13):
    """Poisson lambda(h,b)=alpha(h)*s(b) by alternating exact updates; s has exposure-weighted mean 1."""
    H,B=E.shape;s=np.ones(B);alpha=np.zeros(H);total=E.sum()
    if D.sum()==0:return alpha,s
    for it in range(iters):
        den=E@s;alpha=np.divide(D.sum(1),den,out=np.zeros(H),where=den>0)
        den=alpha@E;new=np.divide(D.sum(0),den,out=np.ones(B),where=den>0)
        sc=(E*new[None]).sum()/total;new/=sc;alpha*=sc
        done=np.max(np.abs(new-s))<tol;s=new
        if done:break
    return alpha,s

def mixture_weight(s,E,D):
    """Profile-likelihood weight w in [0,1] of the seasonal part: m_w(b)=(1-w)+w*s(b), alpha(h) profiled out."""
    if D.sum()==0:return 1.,'no events in window; seasonal part kept'
    Dh=D.sum(1);Db=D
    def nll(w):
        m=(1-w)+w*s;den=E@m
        if np.any((den<=0)&(Dh>0)) or np.any((m<=0)&(Db.sum(0)>0)):return np.inf
        return -(np.sum(Db*np.log(np.where(Db>0,m[None,:],1.)))-np.sum(Dh*np.log(np.where(Dh>0,den,1.))))
    grid=np.linspace(0,1,1001);vals=np.array([nll(v) for v in grid]);i=int(np.argmin(vals))
    from scipy.optimize import minimize_scalar
    lo,hi=grid[max(i-1,0)],grid[min(i+1,1000)]
    if hi>lo:
        f=minimize_scalar(nll,bounds=(lo,hi),method='bounded',options=dict(xatol=1e-10))
        if f.fun<=vals[i]:return float(f.x),'profile likelihood'
    return float(grid[i]),'profile likelihood'

SEASON_CAUSES=['both','recovery','recovery_mix','typed']

def exact_profiles(times,causes,weights,phases,edges,mode,window,floor=0.01):
    """Calendar profiles (K x 24) for the exact season. causes: 0 none, 1 D (or D_other), 2 R, 3 D_trade.
    both: D and R seasonal; recovery: R seasonal, D flat; recovery_mix: R seasonal, D=(1-w)+w*s_D with w from
    the landmark window (pre-specified: last 3 calendar years before the deployment year); typed: D_other and R
    seasonal, D_trade flat. Seasonal profiles are floored at `floor` after normalisation."""
    K=3 if mode=='typed' else 2;E,D=halfmonth_tables(times,causes,weights,phases,edges,K)
    seasonal=[ipf_profile(E,D[:,:,k])[1] for k in range(K)];seasonal=[np.maximum(x,floor) for x in seasonal]
    info=dict(mode=mode,floor=floor)
    if mode=='both':prof=[seasonal[0],seasonal[1]]
    elif mode=='recovery':prof=[np.ones(24),seasonal[1]]
    elif mode=='recovery_mix':
        Ew,Dw=halfmonth_tables(np.asarray(times)[window],np.asarray(causes)[window],np.asarray(weights)[window],np.asarray(phases)[window],edges,K)
        wgt,how=mixture_weight(seasonal[0],Ew,Dw[:,:,0]);prof=[(1-wgt)+wgt*seasonal[0],seasonal[1]];info.update(mix_weight=wgt,mix_note=how,window_delistings=float(Dw[:,:,0].sum()))
    elif mode=='typed':prof=[seasonal[0],seasonal[1],np.ones(24)]
    else:raise ValueError(mode)
    return np.array(prof),info
