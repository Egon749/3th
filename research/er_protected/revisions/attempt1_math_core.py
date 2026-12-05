"""Leaf-static protected updates and convex empirical-loss optimization."""
import numpy as np
from scipy.optimize import minimize

def coherent(C):
    assert np.isfinite(C).all()
    assert C.min() >= -1e-12
    assert np.max(abs(C.sum(-1)-1)) < 1e-12
    assert np.diff(C[...,1:],axis=-2).min() >= -1e-12

def recovery_target(B,C,s=None):
    """Preserve B's D; convex recovery update capped at common last support."""
    coherent(B); coherent(C)
    delta=C[:,-1,2]-B[:,-1,2]
    cap=np.ones(len(B)); positive=delta>0
    cap[positive]=np.minimum(1,np.maximum(B[positive,-1,0],0)/delta[positive])
    scale=cap if s is None else cap*np.asarray(s)
    assert scale.min()>=0 and scale.max()<=1
    T=B.copy();T[:,:,2]=B[:,:,2]+scale[:,None]*(C[:,:,2]-B[:,:,2])
    T[:,:,0]=1-T[:,:,1]-T[:,:,2]
    T[scale==0]=B[scale==0]
    coherent(T);assert np.array_equal(B[:,:,1],T[:,:,1])
    return T,cap

def mix(B,T,lam):
    assert 0<=lam<=1
    if lam==0:return B.copy()
    if lam==1:return T.copy()
    C=B+lam*(T-B);coherent(C);return C

def scalar_fit(A,C,constrained=(2,)):
    """Delta_k=2 lambda C_k+lambda^2 A_k; baseline feasible at zero."""
    A=np.asarray(A);C=np.asarray(C)
    assert A.min()>=-1e-10
    A=np.maximum(A,0.)
    upper=1.
    for k in constrained:
        if C[k]>=0:
            if C[k]>0 or A[k]>0: upper=0.
        elif A[k]>0:upper=min(upper,-2*C[k]/A[k])
    lam=float(np.clip(-C[3]/A[3],0,upper)) if A[3]>0 else (upper if C[3]<0 else 0.)
    delta=2*lam*C+lam*lam*A
    assert delta[3]<=1e-10 and all(delta[k]<=1e-10 for k in constrained)
    return lam,dict(lambda_=lam,upper=float(upper),A=A.tolist(),C=C.tolist(),delta=delta.tolist())

def qvalue(z,L0,b,G):return L0+2*b@z+np.einsum('i,kij,j->k',z,G,z)
def qgrad(z,b,G):return 2*b+2*np.einsum('kij,j->ki',G,z)

def simplex_fit(L0,b,G,objective=None,maximin=False):
    """Convex QCQP in z=(w_N,w_O,w_A), P weight=1-sum(z)."""
    L0=np.asarray(L0);b=np.asarray(b);G=np.asarray(G)
    assert min(np.linalg.eigvalsh(g).min() for g in G)>=-1e-10
    objective=np.array([0,0,0,1.]) if objective is None else np.asarray(objective)
    if maximin:
        fun=lambda x:-x[3]
        jac=lambda x:np.array([0.,0.,0.,-1.])
        cf=lambda x:np.r_[1-x[:3].sum(), L0[1:3]-qvalue(x[:3],L0,b,G)[1:3]-x[3]]
        cj=lambda x:np.vstack([[-1.,-1.,-1.,0.],np.column_stack([-qgrad(x[:3],b,G)[1:3],-np.ones(2)])])
        x0=np.zeros(4);bounds=[(0,1)]*3+[(0,None)]
    else:
        fun=lambda x:float(objective@qvalue(x,L0,b,G))
        jac=lambda x:objective@qgrad(x,b,G)
        cf=lambda x:np.r_[1-x.sum(),L0[1:3]-qvalue(x,L0,b,G)[1:3]]
        cj=lambda x:np.vstack([-np.ones(3),-qgrad(x,b,G)[1:3]])
        x0=np.zeros(3);bounds=[(0,1)]*3
    res=minimize(fun,x0,jac=jac,bounds=bounds,constraints=[dict(type='ineq',fun=cf,jac=cj)],method='SLSQP',options=dict(ftol=1e-13,maxiter=2000))
    assert res.success, f'QCQP solver failed: {res.message}'
    assert np.min(cf(res.x))>=-1e-10,(res.x,cf(res.x))
    z=res.x[:3];w=np.r_[1-z.sum(),z]
    # Do not silently clip a materially infeasible solution.
    assert w.min()>=-1e-10
    w=np.maximum(w,0);w/=w.sum();value=qvalue(w[1:],L0,b,G)
    assert np.max(value[1:3]-L0[1:3])<=1e-10
    if not maximin:assert objective@(value-L0)<=1e-10
    return w,dict(status='passed',message=str(res.message),iterations=int(res.nit),weights=w.tolist(),loss=value.tolist(),difference=(value-L0).tolist(),maximin_gain=float(res.x[3]) if maximin else None,min_constraint=float(np.min(cf(res.x))))
