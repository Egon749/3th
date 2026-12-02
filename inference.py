"""Inference for the frozen 2023/2024/2025 parameter-evidence forests.

Accept already constructed B features in models/feature_order.json order.
No training-company records or cached evaluation routes are required.
"""
from pathlib import Path
import argparse,json,sys
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'research/code'))
from core import leaf_predict,loadnp

METHODS=('Recent','Pooled','Fixed','Evidence_param')
SEEDS=(17,43,101)

def route_member(X,member):
    routes=np.full((len(X),32),-1,np.int32)
    counts=np.zeros_like(routes)
    for leaf,tree in enumerate(member['tree']):
        mask=np.ones(len(X),bool)
        for k,j in enumerate(member['features'][leaf]):
            if j<0:continue
            values=X[:,j]
            mask &= ((values>member['low'][leaf,k])&(values<=member['high'][leaf,k])) | (np.isnan(values)&member['missing'][leaf,k])
        routes[mask,tree]=leaf;counts[mask,tree]+=1
    if not np.all(counts==1):raise ValueError('Fixed leaf regions did not partition these inputs exactly once per tree')
    return routes

def predict(X,year=2024,method='Evidence_param',times=(0.,30.,365.,548.,730.),model_dir=None):
    X=np.asarray(X,float);times=np.asarray(times,float)
    if X.ndim!=2 or X.shape[1]!=79 or np.isinf(X).any():raise ValueError('X must have 79 columns, finite numbers or NaN')
    if times.ndim!=1 or not len(times) or not np.isfinite(times).all() or (times<0).any():raise ValueError('times must be finite nonnegative days')
    if year not in (2023,2024,2025) or method not in METHODS:raise ValueError('Unsupported year or method')
    folder=Path(model_dir) if model_dir is not None else ROOT/'models'
    output=np.zeros((len(X),len(times),3))
    for seed in SEEDS:
        member=loadnp(folder/f'member_{year}_{seed}_{method}.npz')
        assert float(member['member_weight'])==1/3 and float(member['tree_weight'])==1/32
        model=dict(member);model['rates']=np.broadcast_to(member['rates'],(4,*member['rates'].shape))
        # Each file contains one method; reuse the verified native leaf readout.
        leaf=leaf_predict(model,'Evidence_param',times)
        for start in range(0,len(X),256):
            route=route_member(X[start:start+256],member)
            value=np.zeros((len(route),len(times),3))
            for tree in range(32):value+=leaf[route[:,tree]]/32
            output[start:start+len(route)]+=value/3
    return output

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input',type=Path,required=True,help='NumPy .npy matrix with 79 ordered B features')
    ap.add_argument('--output',type=Path,required=True,help='New .npz output; overwrite is rejected')
    ap.add_argument('--year',type=int,choices=[2023,2024,2025],default=2024)
    ap.add_argument('--method',choices=METHODS,default='Evidence_param')
    ap.add_argument('--times',type=float,nargs='+',default=[0,30,365,548,730])
    args=ap.parse_args()
    if args.output.exists():raise SystemExit('Output already exists')
    X=np.load(args.input,allow_pickle=False);P=predict(X,args.year,args.method,args.times)
    with args.output.open('xb') as file:
        np.savez_compressed(file,states=P,times=np.array(args.times),state_order=np.array(['S','D','R']),year=args.year,method=args.method)
    print(json.dumps(dict(rows=len(X),times=len(args.times),states=['S','D','R'],output=str(args.output))))

if __name__=='__main__':main()
