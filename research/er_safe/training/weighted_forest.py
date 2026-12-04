"""Required company/week case-weight adapter of the frozen FD-RSF engine.

Inclusive competing-risk signed logrank score and variance protection are
unchanged, with weighted counts. No regression, shrinkage or calibration.
"""
from dataclasses import asdict
from pathlib import Path
import json,hashlib
import numpy as np
from crforest.core import CompetingRiskForest,ForestConfig,logrank_cr_score
from crforest.partition import tree_feature_subset

def weighted_aj(time,event,weight,grid,n_causes=2):
 t,inv=np.unique(time,return_inverse=True)
 count=np.bincount(inv,weights=weight,minlength=len(t));risk=np.cumsum(count[::-1])[::-1]
 deaths=np.column_stack([np.bincount(inv,weights=weight*(event==k),minlength=len(t)) for k in range(1,n_causes+1)])
 frac=deaths.sum(1)/risk;before=np.r_[1.,np.cumprod(np.maximum(0,1-frac))[:-1]]
 values=np.cumsum(before[:,None]*deaths/risk[:,None],axis=0)
 ix=np.searchsorted(t,grid,side='right')-1;out=np.zeros((len(grid),n_causes));ok=ix>=0;out[ok]=values[ix[ok]];return out

def weighted_parent(time,event,weight,n_causes=2):
 t,bins=np.unique(time,return_inverse=True);risk=np.cumsum(np.bincount(bins,weights=weight,minlength=len(t))[::-1])[::-1]
 deaths=np.array([np.bincount(bins,weights=weight*(event==k),minlength=len(t)) for k in range(1,n_causes+1)])
 other=deaths.sum(0)[None,:]-deaths;inclusive=risk[None,:]+np.cumsum(other,axis=1)-other
 return bins,risk,deaths,inclusive,weight

def weighted_components(left,event,parent):
 bins,risk,deaths,inclusive,weight=parent;size=len(risk)
 lr=np.cumsum(np.bincount(bins,weights=weight*left,minlength=size)[::-1])[::-1]
 ld=np.array([np.bincount(bins,weights=weight*left*(event==k+1),minlength=size) for k in range(len(deaths))])
 other=ld.sum(0)[None,:]-ld;li=lr[None,:]+np.cumsum(other,axis=1)-other
 prop=np.divide(li,inclusive,out=np.zeros_like(li),where=inclusive>0)
 num=(ld-deaths*prop).sum(1)
 correction=np.divide(inclusive-deaths,inclusive-1,out=np.zeros_like(inclusive),where=inclusive>1)
 var=(deaths*prop*(1-prop)*correction*(risk[None,:]>=2)).sum(1)
 return num,var

def weighted_score(left,event,parent,cause_weights):
 u,v=weighted_components(left,event,parent);w=np.asarray(cause_weights);variance=(w*w)@v
 return float(abs(w@u)/np.sqrt(variance)) if variance>1e-18 else 0.

def weighted_cuts(X,weights,count=5,extras=None):
 out=[]
 for j in range(X.shape[1]):
  ok=np.isfinite(X[:,j]);v=X[ok,j];w=weights[ok];cuts=[]
  if len(v) and v.min()<v.max():
   order=np.argsort(v,kind='stable');v=v[order];w=w[order];cs=np.cumsum(w)
   cuts=v[np.searchsorted(cs,np.arange(1,count+1)/(count+1)*cs[-1],side='left')].tolist()
   cuts=[a for a in cuts if a<v.max()]
  cuts+=list((extras or {}).get(str(j),[]));out.append(np.unique(np.asarray(cuts,float)))
 return tuple(out)

def schedules(p,cfg):
 return np.asarray([tree_feature_subset(p,cfg.tree_feature_count,cfg.seed,t,cfg.tree_feature_strategy) for t in range(cfg.n_trees)],int)

class WeightedForest(CompetingRiskForest):
 def fit_weighted(self,X,time,event,groups,weight,shared_cuts,schedule):
  X=np.asarray(X,float);time=np.asarray(time,float);event=np.asarray(event,int);weight=np.asarray(weight,float)
  assert np.isfinite(time).all() and (time>0).all() and np.isfinite(weight).all() and (weight>0).all()
  assert not np.isinf(X).any() and set(np.unique(event))<=set([0,1,2])
  cfg=self.config;assert cfg.global_cell_budget is None and cfg.split_score=='signed_sum'
  unique,g=np.unique(groups,return_inverse=True);G=len(unique);n,p=X.shape
  self.n_features_=p;self.grid_=np.unique(time[event>0]);self.grid_=self.grid_ if len(self.grid_) else np.array([0.])
  self.shared_cuts_=shared_cuts;self.tree_feature_sets_=np.asarray(schedule,int).tolist();self.company_ids_=unique
  self.trees_=[];self.bootstrap_counts_=[];self.candidate_evaluations_=0
  for t in range(cfg.n_trees):
   rng=np.random.default_rng(np.random.SeedSequence([cfg.seed,t,0]));mult=np.bincount(rng.integers(G,size=G),minlength=G)
   self.bootstrap_counts_.append(mult);w=weight*mult[g];rows=np.flatnonzero(w>0);nodes=[];features=np.asarray(schedule[t],int)
   def grow(ids,used,depth,key):
    gi=g[ids];ev=event[ids];support=int(np.count_nonzero(np.bincount(gi,minlength=G)));esupport=int(np.count_nonzero(np.bincount(gi[ev>0],minlength=G)))
    ix=len(nodes);node={'ancestors':sorted(used),'depth':depth,'n':len(ids),'groups':support,'events':esupport,'weight':float(w[ids].sum()),'cause_company_support':[int(np.count_nonzero(np.bincount(gi[ev==k],minlength=G))) for k in [1,2]]};nodes.append(node)
    def leaf():
     node['cif']=weighted_aj(time[ids],ev,w[ids],self.grid_);return ix
    if depth>=cfg.max_depth or support<2*max(cfg.min_leaf,cfg.min_groups) or esupport<2*cfg.min_events:return leaf()
    eligible=features if len(used)<cfg.path_budget else np.asarray(sorted(used))
    rr=np.random.default_rng(np.random.SeedSequence([cfg.seed,t,key,1]));ff=rr.choice(eligible,min(cfg.mtry,len(eligible)),replace=False)
    parent=weighted_parent(time[ids],ev,w[ids]);best=0.;winner=None
    for j in ff:
     x=X[ids,j];missing=np.isnan(x);finite=x[~missing]
     cuts=shared_cuts[j][(shared_cuts[j]>=finite.min())&(shared_cuts[j]<finite.max())] if len(finite) else []
     candidates=[(float(c),ml) for c in cuts for ml in ([False,True] if missing.any() else [False])]
     if missing.any() and len(finite):candidates.append((-np.inf,True))
     for cut,ml in candidates:
      left=(x<=cut)|(missing&ml);self.candidate_evaluations_+=1
      if min(left.sum(),(~left).sum())<cfg.min_leaf:continue
      supp=[np.count_nonzero(np.bincount(gi[s],minlength=G)) for s in [left,~left]]
      if min(supp)<max(cfg.min_leaf,cfg.min_groups):continue
      ec=[np.count_nonzero(np.bincount(gi[s&(ev>0)],minlength=G)) for s in [left,~left]]
      if min(ec)<cfg.min_events:continue
      tc=[np.count_nonzero(np.bincount(gi[s&(ev==cfg.split_target_cause)],minlength=G)) for s in [left,~left]]
      if any(0<a<cfg.split_min_target_groups for a in tc):continue
      score=weighted_score(left,ev,parent,cfg.cause_weights)
      if score>best+1e-14:best=score;winner=(int(j),cut,bool(ml),left)
    if winner is None:return leaf()
    j,cut,ml,left=winner;u,v=weighted_components(left,ev,parent)
    node.update(feature=j,threshold=cut,missing_left=ml,score=best,weighted_cause_deviations=u.tolist(),weighted_cause_variances=v.tolist())
    node['left']=grow(ids[left],used|{j},depth+1,key*2);node['right']=grow(ids[~left],used|{j},depth+1,key*2+1);return ix
   grow(rows,set(),0,1);self.trees_.append(nodes)
  self.bootstrap_counts_=np.asarray(self.bootstrap_counts_,int);self.audit_=self.audit();self.audit_['weighted']=True
  return self

 def leaf_encoding(self,X):
  ids=np.empty((len(X),len(self.trees_)),np.int32);curves=[];offset=0;locations=[]
  for t,nodes in enumerate(self.trees_):
   mapping={}
   for k,node in enumerate(nodes):
    if 'cif' in node:mapping[k]=offset;offset+=1;curves.append(node['cif']);locations.append([t,k])
   def visit(k,ii):
    a=nodes[k]
    if 'cif' in a:ids[ii,t]=mapping[k];return
    x=X[ii,a['feature']];left=(x<=a['threshold'])|(np.isnan(x)&a['missing_left'])
    if left.any():visit(a['left'],ii[left])
    if (~left).any():visit(a['right'],ii[~left])
   visit(0,np.arange(len(X)))
  return ids,np.asarray(curves),np.asarray(locations)

 def save_npz(self,path):
  assert not Path(path).exists();tree_metadata=[];curves=[]
  for tree in self.trees_:
   nt=[]
   for node in tree:
    v={k:a for k,a in node.items() if k!='cif'}
    if 'cif' in node:v['curve_index']=len(curves);curves.append(node['cif'])
    nt.append(v)
   tree_metadata.append(nt)
  meta={'config':asdict(self.config),'n_features':self.n_features_,'trees':tree_metadata,'audit':self.audit_,'shared_cuts':[x.tolist() for x in self.shared_cuts_],'adapter':'weighted_counts_company_bootstrap_v1','parent_shrinkage':False}
  np.savez_compressed(path,metadata=json.dumps(meta),grid=self.grid_,curves=np.asarray(curves),bootstrap_counts=self.bootstrap_counts_,company_ids=self.company_ids_,candidate_slots=np.asarray(self.tree_feature_sets_))

 @classmethod
 def load_npz(cls,path):
  z=np.load(path,allow_pickle=False);m=json.loads(str(z['metadata']));o=cls(ForestConfig(**m['config']));o.grid_=z['grid'];o.n_features_=m['n_features'];o.trees_=m['trees'];c=z['curves']
  for tree in o.trees_:
   for n in tree:
    if 'curve_index' in n:n['cif']=c[n.pop('curve_index')]
  o.audit_=m['audit'];o.candidate_evaluations_=o.audit_['candidate_evaluations'];o.shared_cuts_=tuple(np.array(a) for a in m['shared_cuts']);o.bootstrap_counts_=z['bootstrap_counts'];o.company_ids_=z['company_ids'];o.tree_feature_sets_=z['candidate_slots'].tolist();o.audit();return o

def decode_prediction(pack,indices=None,times=None):
 """Exact native CIF from saved leaf factors, no fitting or source data needed."""
 ids=pack['leaf_ids'] if indices is None else pack['leaf_ids'][indices]
 grid=pack['grid'];curves=pack['leaf_curves']
 if times is not None:
  ix=np.searchsorted(grid,times,side='right')-1;curves=curves[:,np.maximum(0,ix)].copy();curves[:,ix<0]=0.
 out=np.zeros((len(ids),curves.shape[1],2))
 for t in range(ids.shape[1]):out+=curves[ids[:,t]]/ids.shape[1]
 return out
