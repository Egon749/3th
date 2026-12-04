"""Same fixed hierarchical AJ experts for every ER ablation and linear comparator."""
import numpy as np,pandas as pd
from common import *
from evidence import consonant,combine,readout,BITS


def conditional_stats(Q,available,members,oob,recent,roles,panels,ci,t,event,cap,edges,G):
 H=len(edges);left=np.r_[0,edges[:-1]]
 localL=np.zeros((H,2,4));localN=np.zeros((H,2),int);sharedL=localL.copy();sharedN=localN.copy()
 relsum=np.zeros((2,2,G));reln=np.zeros((2,2,G),int);localbeta=[]
 def mean_loss(rr,q,h):
  y=np.where((event[rr]>0)&(t[rr]<=edges[h]),event[rr],0)
  loss=(np.sum(q*q,axis=1)[None,:]+1-2*q[:,y].T)/2
  cnt=np.bincount(ci[rr],minlength=G);present=cnt>0
  means=np.array([(np.bincount(ci[rr],weights=loss[:,j],minlength=G)[present]/cnt[present]).mean() for j in range(4)]) if present.any() else np.zeros(4)
  return means,int(present.sum())
 for h in range(H):
  valid=members&oob&recent&(t>left[h])&(cap>=edges[h]);bs=[]
  for e,role in enumerate([3,4]):
   rr=np.flatnonzero(valid&(roles==role));localL[h,e],localN[h,e]=mean_loss(rr,Q[h],h)
   bs.append(consonant(localL[h,e],localN[h,e],available[h]))
   rr=np.flatnonzero(valid&(panels==e));sharedL[h,e],sharedN[h,e]=mean_loss(rr,Q[h],h)
  localbeta.append(bs)
  vr=np.flatnonzero(valid&(roles==5))
  if not len(vr):continue
  y=np.where((event[vr]>0)&(t[vr]<=edges[h]),event[vr],0)
  for variant,anchor in enumerate([False,True]):
   for e in range(2):
    q=readout(bs[e],available[h],anchor)@Q[h];loss=(np.sum(q*q)+1-2*q[y])/2
    relsum[variant,e]+=np.bincount(ci[vr],weights=loss,minlength=G);reln[variant,e]+=np.bincount(ci[vr],minlength=G)
 return localbeta,localN,sharedL,sharedN,relsum,reln


def curve_stats(C,members,oob,recent,panels,ci,t,event,cap,edges,G):
 rr=np.flatnonzero(members&oob&recent);L=np.zeros((2,4));N=np.zeros(2,int)
 if not len(rr):return L,N
 values=[]
 for c in range(4):
  P=np.broadcast_to(C[c],(len(rr),len(edges),3));values.append(complete_losses(P,edges,cap[rr],t[rr],event[rr])/2)
 values=np.asarray(values).T
 for e in range(2):
  use=panels[rr]==e;cnt=np.bincount(ci[rr[use]],minlength=G);present=cnt>0;N[e]=present.sum()
  if N[e]:
   for c in range(4):L[e,c]=(np.bincount(ci[rr[use]],weights=values[use,c],minlength=G)[present]/cnt[present]).mean()
 return L,N


def fit(data,rows,forests,out,year):
 X=data['X_B'];t=data['time'];event=data['event'];ids=data['groups'];codes,ci=np.unique(ids,return_inverse=True);G=len(codes)
 recent=rows.entry_year.to_numpy()>=year-3;roles=hashed(ids,CFG['local_roles_key'],6);panels=hashed(ids,CFG['shared_panel_key'],2)
 cap=(pd.Timestamp(f'{year}-01-01',tz='Asia/Shanghai')-pd.to_datetime(rows.observed_at)).dt.total_seconds().to_numpy()/86400
 assert (t<=cap+1e-8).all()
 edges=np.arange(30,np.ceil(t.max()/30)*30+1,30);root_q={};prefix=len(edges)
 seedenc=[]
 for s,f in zip(CFG['seeds'],forests):
  assert np.array_equal(f.company_ids_,codes);routes,_,locations=f.leaf_encoding(X);seedenc.append((routes,locations))
  for ti in range(32):
   w=data['weight']*f.bootstrap_counts_[ti,ci];keep=w>0;q,_,valid=aj(t[keep],event[keep],w[keep],edges)
   n=int(np.argmax(~valid)) if (~valid).any() else len(edges);assert n>0;prefix=min(prefix,n);root_q[(s,ti)]=q
 edges=edges[:prefix];H=len(edges);bases=[];transitions=[];uniform=[];anchored=[];conditional=[];complete=[];linear=[]
 leafrows=[];localrel=[];diagnostics=[];allroutes=[];alllocations=[];offset=0
 for seed,f,(routes,locations) in zip(CFG['seeds'],forests,seedenc):
  for ti,tree in enumerate(f.trees_):
   mapping,desc,anc,ancestors,features=hierarchy(tree,locations,ti)
   w=data['weight']*f.bootstrap_counts_[ti,ci];inbag=w>0;oob=~inbag
   rq=root_q[(seed,ti)][:H];pooled={0:rq};node_raw={};node_members={};counts={}
   for ni in [0]+ancestors+[n for n in mapping if n!=0]:
    if ni in node_raw:continue
    members=np.isin(routes[:,ti],desc[ni]);node_members[ni]=members;src=[];valids=[];support=[]
    for source,mask in [('P',np.ones(len(t),bool)),('N',recent),('O',~recent)]:
     keep=members&inbag&mask;q,_,valid=aj(t[keep],event[keep],w[keep],edges);src.append(q);valids.append(valid)
     support.append(dict(companies=int(np.unique(ci[keep]).size),weight=float(w[keep].sum()),events_D=int(np.unique(ci[keep&(event==1)]).size),events_R=int(np.unique(ci[keep&(event==2)]).size),last_followup=float(t[keep].max()) if keep.any() else 0.))
    node_raw[ni]=(src,valids);counts[ni]=support
    if ni!=0:
     parent=0 if ni in ancestors else anc[ni]
     pooled[ni]=np.where(valids[0][:,None],src[0],pooled[parent])
   leaves=[];sumrel=np.zeros((2,2,G));nrel=np.zeros((2,2,G),int)
   for ni,li in mapping.items():
    parent=anc[ni];src,valids=node_raw[ni];A=pooled[parent] if ni!=0 else rq
    Q=np.stack([pooled[ni],np.where(valids[1][:,None],src[1],A),np.where(valids[2][:,None],src[2],A),A],axis=1)
    availability=np.column_stack([np.ones(H,bool),valids[1],valids[2],np.ones(H,bool)])
    C=recurse(np.moveaxis(Q,1,0));avfull=np.array([True,counts[ni][1]['companies']>0,counts[ni][2]['companies']>0,True])
    stats=conditional_stats(Q,availability,node_members[ni],oob,recent,roles,panels,ci,t,event,cap,edges,G)
    lb,ln,sl,sn,sums,nums=stats;sumrel+=sums;nrel+=nums
    fl,fn=curve_stats(C,node_members[ni],oob,recent,panels,ci,t,event,cap,edges,G)
    leaves.append(dict(ni=ni,li=li,Q=Q,C=C,available=availability,avfull=avfull,lb=lb,ln=ln,sl=sl,sn=sn,fl=fl,fn=fn))
   rs=np.zeros((2,2))
   for variant in range(2):
    for e in range(2):
     present=nrel[variant,e]>0;n=int(present.sum());loss=float((sumrel[variant,e,present]/nrel[variant,e,present]).mean()) if n else None
     penalty=float(np.sqrt(np.log(80)/(2*n))) if n else None;r=max(0.,1-loss-penalty) if n else 0.;rs[variant,e]=r
     localrel.append(dict(seed=seed,tree=ti,variant=['uniform','anchor'][variant],module=e,n_companies=n,loss=loss,reliability=r))
   for d in leaves:
    C=d['C'];Q=d['Q'];av=d['available'];uc=np.empty((H,3));ac=np.empty_like(uc)
    for h in range(H):
     for variant,(buf,anchor) in enumerate([(uc,False),(ac,True)]):
      mass,K,R,active=combine(d['lb'][h],rs[variant],av[h]);buf[h]=readout(mass,av[h],anchor)@Q[h]
    pc=[];fc=[]
    shared_beta={tau:[[consonant(d['sl'][h,e],int(d['sn'][h,e]),av[h],tau) for e in range(2)] for h in range(H)] for tau in [1,.1,.01]}
    full_beta={tau:[consonant(d['fl'][e],int(d['fn'][e]),d['avfull'],tau) for e in range(2)] for tau in [1,.1,.01]}
    for param_index,param in enumerate(CFG['parameters']):
     r,tau=param['r'],param['tau']
     if r==0:q=Q[:,0].copy();alpha=np.array([1.,0.,0.,0.]);mass={int(BITS[d['avfull']].sum()):1.};K=0.;active=0
     else:
      q=np.empty((H,3))
      for h in range(H):
       m,*_=combine(shared_beta[tau][h],[r,r],av[h]);q[h]=readout(m,av[h],True)@Q[h]
      mass,K,R,active=combine(full_beta[tau],[r,r],d['avfull']);alpha=readout(mass,d['avfull'],True)
     pc.append(q);fc.append(np.einsum('c,chk->hk',alpha,C))
     diagnostics.append(dict(leaf=offset+d['li'],seed=seed,tree=ti,param=param_index,r=r,tau=tau,Theta_mass=mass.get(int(BITS[d['avfull']].sum()),0),conflict=K,active_modules=active,
      P_weight=alpha[0],N_weight=alpha[1],O_weight=alpha[2],A_weight=alpha[3],panel0_companies=int(d['fn'][0]),panel1_companies=int(d['fn'][1])))
    lc=[z['N']*C[1]+z['O']*C[2]+z['A']*C[3] for z in CFG['linear_grid']]
    bases.append(C);transitions.append(Q);uniform.append(recurse(uc));anchored.append(recurse(ac));conditional.append(np.asarray(pc));complete.append(np.asarray(fc));linear.append(np.asarray(lc))
    leafrows.append(dict(leaf=offset+d['li'],seed=seed,tree=ti,node=d['ni'],ancestor=anc[d['ni']],q=len(features[d['ni']]),
      old_companies=counts[d['ni']][2]['companies'],recent_companies=counts[d['ni']][1]['companies'],recent_zero_events=counts[d['ni']][1]['events_D']==0,
      recent_native_supported_intervals=int(d['available'][:,1].sum()),old_native_supported_intervals=int(d['available'][:,2].sum())))
   print('TREE',year,seed,ti,'leaves',len(leaves),flush=True)
  allroutes.append(routes+offset);alllocations.append(locations);offset+=len(locations)
 # leaf_encoding orders seed/tree/node, exactly the append order above.
 leaves=pd.DataFrame(leafrows);assert np.array_equal(leaves.leaf,np.arange(offset))
 B=np.stack(bases);cq=np.moveaxis(np.asarray(conditional),1,0);F=np.moveaxis(np.asarray(complete),1,0);Lin=np.moveaxis(np.asarray(linear),1,0)
 methods=['Pooled_AJ','ER_local_uniform','ER_local_anchor']+[f'COND_{i}' for i in range(len(CFG['parameters']))]+[f'CURVE_{i}' for i in range(len(CFG['parameters']))]+[f'LINEAR_{i}' for i in range(len(CFG['linear_grid']))]
 curves=np.concatenate([B[:,0][None],np.asarray(uniform)[None],np.asarray(anchored)[None],recurse(cq),F,Lin])
 assert np.isfinite(curves).all() and curves.min()>-1e-12 and abs(curves.sum(-1)-1).max()<1e-12 and np.diff(curves[...,1:],axis=-2).min()>-1e-12
 if out:
  leaves.to_csv(out/'private/leaves.csv',index=False);pd.DataFrame(diagnostics).to_parquet(out/'private/evidence_diagnostics.parquet',index=False)
  csv(out/'results/local_reliability.csv',localrel)
  diag=pd.DataFrame(diagnostics);csv(out/'results/evidence_summary.csv',diag.groupby(['param','r','tau']).agg(leaves=('leaf','size'),Theta_mean=('Theta_mass','mean'),active_mean=('active_modules','mean'),conflict_max=('conflict','max'),P_mean=('P_weight','mean'),N_mean=('N_weight','mean'),O_mean=('O_weight','mean'),A_mean=('A_weight','mean'),panel0_median=('panel0_companies','median'),panel1_median=('panel1_companies','median')).reset_index())
 return dict(edges=edges,curves=curves,conditional_q=cq,basis=B,methods=np.array(methods),train_routes=np.concatenate(allroutes,axis=1),locations=alllocations)
