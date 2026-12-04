from pathlib import Path
import hashlib,json,sys
import numpy as np,pandas as pd
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'code'))
sys.path.insert(0,str(HERE.parent/'vendor'))
sys.path.insert(0,str(HERE.parent/'er_safe/training'))
from weighted_forest import WeightedForest,ForestConfig,weighted_cuts,schedules
from core import route_metadata,routing_matrix
from exact_decomposition import CIFExpansion
from frozen_scoring import primitive,losses
CFG=json.loads((HERE/'protocol.json').read_text());STATES=['S','D','R','joint']
TRAIN_COLS=['row_id','code','entry_year','landmark','observed_at','annual_time','annual_event','label_cutoff']

def load(p):return dict(np.load(p,allow_pickle=False))
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4<<20),b''):h.update(b)
 return h.hexdigest()
def js(p,obj):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 def conv(x):
  if isinstance(x,np.generic):return x.item()
  if isinstance(x,np.ndarray):return x.tolist()
  raise TypeError(type(x).__name__)
 with p.open('x') as f:json.dump(obj,f,ensure_ascii=False,indent=2,default=conv,allow_nan=False)
def csv(p,rows):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);pd.DataFrame(rows).to_csv(p,index=False,mode='x')
def hashed(codes,key,n):return np.asarray([int.from_bytes(hashlib.sha256((key+':'+str(c)).encode()).digest()[:8],'big')%n for c in codes])
def groups(rows,year):
 firm=rows[['code','entry_year']].drop_duplicates().sort_values('code');assert not firm.code.duplicated().any()
 firm['bucket']=hashed(firm.code,CFG['outer_role_key'],5);firm['recent']=firm.entry_year>=year-3
 firm['role']=np.where(~firm.recent|(firm.bucket<3),'train',np.where(firm.bucket==3,'tune','certify'))
 firm['fold']=hashed(firm.code,CFG['fold_key'],CFG['crossfit_folds']);return firm

def aj(t,j,w,edges):
 H=len(edges);q=np.full((H,3),np.nan);p=np.zeros((H,3));p[:,0]=1
 if not len(t):return q,p,np.zeros(H,bool)
 assert (t>0).all() and (w>0).all()
 tt,ix=np.unique(t,return_inverse=True);risk=np.cumsum(np.bincount(ix,weights=w)[::-1])[::-1]
 d=np.column_stack([np.bincount(ix,weights=w*(j==k),minlength=len(tt)) for k in [1,2]])
 frac=d.sum(1)/risk;assert frac.max()<=1+1e-12
 before=np.r_[1.,np.cumprod(np.maximum(0,1-frac))[:-1]];F=np.cumsum(before[:,None]*d/risk[:,None],axis=0)
 at=np.searchsorted(tt,edges,side='right')-1;ok=at>=0;p[ok,1:]=F[at[ok]];p[:,0]=1-p[:,1:].sum(1)
 prev=np.vstack([[1.,0.,0.],p[:-1]]);support=(edges<=t.max())&(prev[:,0]>1e-14)
 q[support,1:]=(p[support,1:]-prev[support,1:])/prev[support,0,None];q[support,0]=1-q[support,1:].sum(1)
 return q,p,support

def recurse(q):
 q=np.asarray(q);assert np.isfinite(q).all() and q.min()>-1e-12 and abs(q.sum(-1)-1).max()<1e-12
 s=np.cumprod(q[...,0],axis=-1);prev=np.concatenate([np.ones((*s.shape[:-1],1)),s[...,:-1]],axis=-1)
 return np.concatenate([s[...,None],np.cumsum(prev[...,None]*q[...,1:],axis=-2)],axis=-1)

def hierarchy(tree,locations,ti):
 mapping={int(n):i for i,(t,n) in enumerate(locations) if t==ti};desc={};anc={};features={}
 def walk(ni,used,a):
  node=tree[ni];features[ni]=used
  if 'cif' in node or 'curve_index' in node:
   desc[ni]=[mapping[ni]];anc[ni]=a if len(used)>1 else 0;return desc[ni]
  f=int(node['feature']);na=ni if f not in used and len(used)==1 else a
  nu=used if f in used else (*used,f);assert len(nu)<=2
  desc[ni]=walk(node['left'],nu,na)+walk(node['right'],nu,na);return desc[ni]
 walk(0,(),0);return mapping,desc,anc,sorted(set(anc.values())-{0}),features

def forest_predict(C,routes):
 W=routing_matrix(routes,len(C));return (W@C.reshape(len(C),-1)).reshape(len(routes),C.shape[1],3)
def complete_losses(P,edges,cap,time,event):
 h=np.minimum(cap,edges[-1]);assert h.min()>0
 return losses(primitive(P[:,:,1:],edges),h,time,event)[0][:,3]
def conditional_losses(Q,edges,cap,time,event):
 valid=(time[:,None]>np.r_[0,edges[:-1]])&(cap[:,None]>=edges)
 assert np.isfinite(Q).all() and Q.min()>-1e-12 and abs(Q.sum(2)-1).max()<1e-12
 y=np.where((event[:,None]>0)&(time[:,None]<=edges),event[:,None],0)
 loss=np.sum(Q*Q,axis=2)+1-2*np.take_along_axis(Q,y[:,:,None],axis=2)[:,:,0]
 return np.sum(np.where(valid,loss,0),axis=1),valid.sum(1)
def company_scores(P,edges,cap,time,event,codes,Q=None):
 full=complete_losses(P,edges,cap,time,event)
 if Q is None:num=np.full(len(P),np.nan);den=np.zeros(len(P))
 else:num,den=conditional_losses(Q,edges,cap,time,event)
 f=pd.DataFrame(dict(code=codes,full=full,cond_sum=num,cond_count=den))
 g=f.groupby('code',sort=True).agg(full=('full','mean'),cond_sum=('cond_sum','sum'),cond_count=('cond_count','sum'))
 g['conditional']=np.divide(g.cond_sum,g.cond_count,out=np.full(len(g),np.nan),where=g.cond_count>0)
 return g
