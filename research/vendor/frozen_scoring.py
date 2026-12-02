"""Unmodified exact integration functions reused from the frozen baseline."""
import numpy as np

def primitive(P,grid):
 """All states, right-continuous steps, with exact integrals of p and p^2."""
 T=np.r_[0.,grid];f=np.concatenate([np.zeros((len(P),1,2)),P],axis=1);p=np.concatenate([(1-f.sum(2))[:,:,None],f],axis=2)
 c=np.concatenate([np.zeros((len(P),1,3)),np.cumsum(p[:,:-1]*np.diff(T)[None,:,None],axis=1)],axis=1)
 c2=np.concatenate([np.zeros((len(P),1,3)),np.cumsum(p[:,:-1]**2*np.diff(T)[None,:,None],axis=1)],axis=1)
 def at(t):
  t=np.asarray(t,float);ix=np.searchsorted(T,t,side='right')-1;idx=np.arange(len(P));v=p[idx,ix];d=(t-T[ix])[:,None]
  return v,c[idx,ix]+v*d,c2[idx,ix]+v*v*d
 return at

def losses(at,h,time,event):
 pred,ih,i2=at(h);upto=np.where(event>0,np.minimum(time,h),h);_,ib,_=at(upto)
 loss=i2.copy();loss[:,0]=i2[:,0]-2*ib[:,0]+upto
 for k in [1,2]:
  flag=event==k;loss[:,k]=i2[:,k]-2*(ih[:,k]-ib[:,k])*flag+np.maximum(h-time,0)*flag
 ibs=loss/h[:,None];truth=np.zeros((len(h),3));truth[:,0]=(event==0)|(time>h)
 for k in [1,2]:truth[:,k]=(event==k)&(time<=h)
 brier=(pred-truth)**2
 assert ibs.min()>-1e-12 and brier.min()>=0
 return np.column_stack([ibs,ibs.sum(1)]),np.column_stack([brier,brier.sum(1)]),np.column_stack([pred,pred.sum(1)]),np.column_stack([truth,truth.sum(1)])
