"""Post-fit descriptive squared-error identity; never a model-selection input."""
import argparse
from common import *
from audit import local_artifact

def terms(P0,P1,edges,h,time,event):
 square=[];cross=[]
 for i in range(len(P0)):
  cuts=np.unique(np.r_[0,h[i],edges[edges<h[i]],time[i] if 0<time[i]<h[i] else h[i]])
  mid=(cuts[:-1]+cuts[1:])/2;ix=np.searchsorted(edges,mid,side='right')-1
  p0=P0[i,np.maximum(ix,0)].copy();p1=P1[i,np.maximum(ix,0)].copy();p0[ix<0]=[1.,0.,0.];p1[ix<0]=[1.,0.,0.]
  truth=np.eye(3)[np.where((event[i]>0)&(mid>=time[i]),event[i],0).astype(int)];d=p1-p0;w=np.diff(cuts)/h[i]
  square.append(w@(d*d));cross.append(w@(2*(p0-truth)*d))
 A=np.asarray(square);B=np.asarray(cross);return np.column_stack([A,A.sum(1)]),np.column_stack([B,B.sum(1)])

def run(root,v):
 allrows=[];error=0.
 for y in CFG['years']:
  out=root/f'year_{y}';base=local_artifact(out/f'private/predictions_{y}_Pooled_AJ.npz');rows=pd.read_parquet(v/f'baseline/data/{y}_test_rows.parquet',columns=['row_id','code','annual_time','annual_event']);lookup=pd.Series(np.arange(len(rows)),index=rows.row_id)
  bs=pd.read_parquet(out/f'private/scores_{y}_Pooled_AJ.parquet').set_index(['row_id','months'])
  for method in ['Tuned_ER','Tuned_linear']:
   P=local_artifact(out/f'private/predictions_{y}_{method}.npz')['states'];f=pd.read_parquet(out/f'private/scores_{y}_{method}.parquet')
   for mo,g in f.groupby('months'):
    ix=lookup.loc[g.row_id].to_numpy();A,B=terms(base['states'][ix],P[ix],base['edges'],g.h_days.to_numpy(),rows.annual_time.to_numpy()[ix],rows.annual_event.to_numpy()[ix]);b=bs.loc[pd.MultiIndex.from_arrays([g.row_id,np.full(len(g),mo)],names=['row_id','months'])]
    err=float(abs(A+B-(g[[f'IBS_{s}' for s in STATES]].to_numpy()-b[[f'IBS_{s}' for s in STATES]].to_numpy())).max());error=max(error,err);assert err<1e-10
    for k,s in enumerate(STATES):
     z=pd.DataFrame(dict(code=g.code.to_numpy(),square=A[:,k],cross=B[:,k]));z=z.groupby('code').mean().reset_index();z['year']=y;z['months']=mo;z['method']=method;z['state']=s;allrows.append(z)
 comp=pd.concat(allrows);result=[]
 for scope,years in {'all':[2023,2024,2025],'2024on':[2024,2025],**{str(y):[y] for y in CFG['years']}}.items():
  for (mo,m,s),g in comp[comp.year.isin(years)].groupby(['months','method','state']):result.append(dict(scope=scope,months=mo,method=m,state=s,square_term=g.square.mean(),cross_term=g.cross.mean(),difference=(g.square+g.cross).mean(),companies=len(g)))
 csv(root/'compare/loss_decomposition.csv',result);js(root/'audit/loss_decomposition_check.json',dict(status='passed',max_identity_error=error,descriptive_only=True,not_used_for_selection=True))
 print('LOSS DECOMPOSITION PASSED',error,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--v1-root',type=Path,required=True);a=p.parse_args();run(a.run,a.v1_root)
