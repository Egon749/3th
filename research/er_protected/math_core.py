"""Leaf-static protected updates and convex empirical-loss optimization."""
import numpy as np
import cvxpy as cp
from scipy.optimize import minimize,nnls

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
    zvar=cp.Variable(3);gain=cp.Variable() if maximin else None
    # Every G is a Gram matrix of actual paired curve residuals. psd_wrap
    # informs canonicalization; the eigenvalue check above remains mandatory.
    delta=[2*b[k]@zvar+cp.quad_form(zvar,cp.psd_wrap(G[k])) for k in range(4)]
    constraints=[zvar>=0,cp.sum(zvar)<=1]
    constraints += [delta[k]+(gain if maximin else 0)<=0 for k in [1,2]]
    if maximin:constraints.append(gain>=0)
    obj=-gain if maximin else sum(objective[k]*delta[k] for k in range(4))
    prob=cp.Problem(cp.Minimize(obj),constraints)
    prob.solve(solver='CLARABEL',tol_gap_abs=1e-12,tol_gap_rel=1e-12,tol_feas=1e-12,max_iter=500)
    assert prob.status in ['optimal','optimal_inaccurate'],f'No conic initializer: {prob.status}'
    # A conic candidate is never the accepted solution. Refine the original
    # smooth QCQP and independently certify its convex KKT conditions.
    start=np.r_[np.asarray(zvar.value),float(gain.value)] if maximin else np.asarray(zvar.value)
    # Move inside the feasible set along the segment to the Pooled vertex.
    # The exact boundary point can be microscopically infeasible after a cone
    # solve; beginning an SQP line search there is unnecessarily degenerate.
    start=np.maximum(start,0)*.5
    def lossdelta(z):return 2*b@z+np.einsum('i,kij,j->k',z,G,z)
    def cf(x):
        return np.r_[1-x[:3].sum(),-lossdelta(x[:3])[1:3]-(x[3] if maximin else 0)]
    def cj(x):
        J=np.vstack([-np.ones(3),-qgrad(x[:3],b,G)[1:3]])
        return np.column_stack([J,[0.,-1.,-1.]]) if maximin else J
    fun=(lambda x:-x[3]) if maximin else (lambda x:float(objective@lossdelta(x)))
    jac=(lambda x:np.array([0.,0.,0.,-1.])) if maximin else (lambda x:objective@qgrad(x,b,G))
    res=minimize(fun,start,jac=jac,bounds=[(0,None)]*len(start),constraints=[dict(type='ineq',fun=cf,jac=cj)],method='SLSQP',options=dict(ftol=1e-13,maxiter=2000))
    assert res.success,f'QCQP refinement failed: {res.message}'
    z=res.x[:3];gain_value=float(res.x[3]) if maximin else 0.
    feasible=np.r_[z,1-z.sum(),L0[1:3]-qvalue(z,L0,b,G)[1:3]-gain_value]
    assert feasible.min()>=-1e-10
    g=np.r_[res.x,cf(res.x)];J=np.vstack([np.eye(len(res.x)),cj(res.x)]);active=g<=1e-7
    multiplier=np.zeros(len(g));multiplier[active]=nnls(J[active].T,jac(res.x),maxiter=1000)[0]
    dualerr=float(abs(jac(res.x)-J.T@multiplier).max());comp=float(abs(g*multiplier).max())
    assert dualerr<1e-7 and comp<1e-9,(dualerr,comp)
    w=np.r_[1-z.sum(),z]
    # Do not silently clip a materially infeasible solution.
    assert w.min()>=-1e-10
    w=np.maximum(w,0);w/=w.sum();value=qvalue(w[1:],L0,b,G)
    assert np.max(value[1:3]-L0[1:3])<=1e-10
    if not maximin:assert objective@(value-L0)<=1e-10
    return w,dict(status='passed',solver='CLARABEL initializer + SLSQP refinement + independent convex KKT',conic_initializer_status=prob.status,message=str(res.message),iterations=int(res.nit),conic_iterations=int(prob.solver_stats.num_iters),weights=w.tolist(),loss=value.tolist(),difference=(value-L0).tolist(),maximin_gain=gain_value if maximin else None,min_constraint=float(feasible.min()),stationarity_error=dualerr,complementarity_error=comp)
