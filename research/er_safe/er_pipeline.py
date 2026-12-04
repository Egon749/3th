"""Standalone entry point. Frozen code and private inputs are read-only."""
import argparse, hashlib, json, sys, time
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'code'))
from core import route_metadata,routing_matrix
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vendor'))
from frozen_scoring import primitive,losses
from exact_decomposition import CIFExpansion,region_indicator
from er import consonant,combine,readout,recurse,weighted_aj
HERE=Path(__file__).resolve().parent
CFG=json.loads((HERE/'protocol.json').read_text())['er'];METHODS=CFG['methods'];STATES=['S','D','R','joint']

def js(p,obj):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    def convert(o):
        if isinstance(o,np.generic):return o.item()
        if isinstance(o,np.ndarray):return o.tolist()
        raise TypeError(type(o).__name__)
    with p.open('x') as f:json.dump(obj,f,ensure_ascii=False,indent=2,default=convert,allow_nan=False)

def csv(p,rows):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);pd.DataFrame(rows).to_csv(p,index=False,mode='x')

def load(p):return dict(np.load(p,allow_pickle=False))
def digest(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(4<<20),b''):h.update(chunk)
    return h.hexdigest()

def roles(codes):
    return np.array([int.from_bytes(hashlib.sha256((CFG['role_key_version']+':'+str(c)).encode()).digest()[:8],'big')%6 for c in codes])

def hierarchy(tree,locations,ti):
    mapping={int(n):i for i,(t,n) in enumerate(locations) if t==ti};desc={};anc={};feats={}
    def walk(ni,used,ancestor):
        node=tree[ni];feats[ni]=tuple(used)
        if 'curve_index' in node:
            desc[ni]=[mapping[ni]];anc[ni]=ancestor if len(used)>1 else 0;return desc[ni]
        f=int(node['feature']);nxt=ancestor
        if f not in used and len(used)==1:nxt=ni
        nu=used if f in used else (*used,f);assert len(nu)<=2
        desc[ni]=walk(node['left'],nu,nxt)+walk(node['right'],nu,nxt);return desc[ni]
    walk(0,(),0)
    ancestors=sorted(set(anc.values())-{0})
    assert all(len(feats[a])==1 for a in ancestors)
    return mapping,desc,anc,ancestors,feats

def fit_year(v,out,year):
    started=time.time();out=Path(out);out.mkdir(exist_ok=False);(out/'private').mkdir();(out/'results').mkdir();(out/'audit').mkdir()
    js(out/'audit/protocol.json',CFG)
    rows=pd.read_parquet(v/f'baseline/data/{year}_train_rows.parquet')
    X=load(v/f'baseline/data/{year}_train.npz')['X_B'];ids=rows.code.astype(str).to_numpy();codes,ci=np.unique(ids,return_inverse=True);G=len(codes)
    role=roles(codes);weeks=np.bincount(ci);recent=rows.entry_year.to_numpy()>=year-3
    cap=(pd.Timestamp(f'{year}-01-01',tz='Asia/Shanghai')-pd.to_datetime(rows.observed_at)).dt.total_seconds().to_numpy()/86400
    assert (cap>0).all();assert np.array_equal(role[ci],roles(ids))
    allcurves=[];allq=[];allweights=[];allmasses=[];leafinfo=[];calrecords=[];supportrecords=[];evidrecords=[];trainroutes=[];testmeta=[];oobaudit=[];erdiagnostics=[];offset=0;maxaj=0.
    for seed in CFG['seeds']:
        cache=load(v/f'cache/{year}_final_seed{seed}.npz');model=load(v/f'baseline/models/{year}_B_{seed}.npz');meta=json.loads(str(model['metadata']));edges=cache['edges'];H=len(edges);left=np.r_[0,edges[:-1]]
        assert np.array_equal(rows.row_id,cache['row_ids']);assert np.array_equal(ids,cache['company_ids']);assert np.array_equal(cache['entry_year'],rows.entry_year)
        assert np.array_equal(model['bootstrap_counts'],cache['bootstrap_counts']);assert np.array_equal(model['company_ids'][cache['company_index']],ids)
        assert np.allclose(cache['time'],rows.annual_time,rtol=0,atol=1e-9);assert np.array_equal(cache['event'],rows.annual_event)
        assert np.allclose(cache['base_weight'],1/weeks[ci],rtol=0,atol=1e-14)
        t=cache['time'];event=cache['event'];assert (t<=cap+1e-8).all()
        calculated=route_metadata(X,meta,cache['locations']);assert np.array_equal(calculated,cache['train_routes'])
        trainroutes.append(calculated+offset);testmeta.append((meta,cache['locations'],offset))
        seedq=np.full((len(METHODS),len(cache['locations']),H,3),np.nan);seedweights=np.full((len(cache['locations']),H,3),np.nan);seedmasses=np.full((len(cache['locations']),H,8),np.nan)
        for ti,tree in enumerate(meta['trees']):
            mapping,desc,anc,ancestors,feat=hierarchy(tree,cache['locations'],ti)
            mult=cache['bootstrap_counts'][ti,cache['company_index']];inbag=mult>0;oob=~inbag;weight=mult/weeks[ci]
            # Training-company bootstraps contain no OOB label in tree's split scoring.
            assert not set(ci[inbag])&set(ci[oob]);groups=[set(ci[oob&recent&(role[ci]==g)]) for g in range(6)]
            assert all(not groups[a]&groups[b] for a in range(6) for b in range(a))
            nodes=[0]+ancestors+[n for n in mapping if n!=0];nodes=list(dict.fromkeys(nodes))
            raw={};members={};qnet={};beta_by={};mass_by={};alpha_by={}
            for ni in nodes:
                routed=np.isin(calculated[:,ti],desc[ni]);members[ni]=routed
                source=[];points=[]
                for src in ['recent','old','pooled']:
                    keep=routed&inbag&(recent if src=='recent' else ~recent if src=='old' else True)
                    q,p,valid=weighted_aj(t[keep],event[keep],weight[keep],edges);source.append(q);points.append(p)
                    for h,(a,b) in enumerate(zip(left,edges)):
                        z=keep&(t>a);wd=weight[z];company_weights=np.bincount(ci[z],weights=wd,minlength=G);pos=company_weights[company_weights>0]
                        supportrecords.append(dict(year=year,seed=seed,tree=ti,node=ni,layer='root' if ni==0 else 'ancestor' if ni in ancestors else 'leaf',source=src,day=int(b),at_risk_companies=int(np.unique(ci[z]).size),cover_companies=int(np.unique(ci[keep&(t>=b)]).size),D_companies=int(np.unique(ci[keep&(t>a)&(t<=b)&(event==1)]).size),R_companies=int(np.unique(ci[keep&(t>a)&(t<=b)&(event==2)]).size),risk_weight=float(wd.sum()),exposure=float((weight[keep]*np.maximum(0,np.minimum(t[keep],b)-a)).sum()),company_ESS=float(pos.sum()**2/(pos@pos)) if len(pos) else 0.,available=bool(valid[h])))
                raw[ni]=source
                if ni in mapping:
                    li=mapping[ni];ref=cache['reference'][li];expected=np.column_stack([1-np.cumsum(ref[:H]+ref[H:2*H]),np.cumsum(ref[:H]),np.cumsum(ref[H:2*H])]);err=float(abs(expected-points[2]).max());maxaj=max(maxaj,err);assert err<1e-10,(seed,ti,ni,err)
            qnet[0]=np.repeat(raw[0][2][None],len(METHODS),axis=0)
            root_valid=np.isfinite(qnet[0][0]).all(1);root_prefix=int(np.argmax(~root_valid)) if (~root_valid).any() else H
            assert root_prefix>0
            # Never extrapolate a root tail; all downstream coefficients share this prefix.
            qnet[0][:,root_prefix:]=np.nan
            def candidates(ni,parent,method_index=0):return np.stack([raw[ni][0],raw[ni][1],qnet[parent][method_index]],axis=1)
            def yloss(q,rr,h):
                y=np.where((event[rr]>0)&(t[rr]<=edges[h]),event[rr],0)
                return (np.sum(q*q,axis=-1)+1-2*q[...,y].T)/2
            def valid_rows(ni,group,h):return np.flatnonzero(members[ni]&oob&recent&(role[ci]==group)&(t>left[h])&(cap>=edges[h]))
            for layer,layernodes,roleids in [('ancestor',ancestors,[0,1,2]),('leaf',list(mapping),[3,4,5])]:
                # A root-only tree has no duplicate leaf calibration.
                layernodes=[n for n in layernodes if n!=0]
                relsum=np.zeros((2,G));reln=np.zeros((2,G),int)
                for ni in layernodes:
                    parent=0 if layer=='ancestor' else anc[ni];Q=candidates(ni,parent);av=np.isfinite(Q).all(2);betas=[[],[]];ns=[[],[]]
                    for h in range(H):
                        if h>=root_prefix:
                            for j in range(2):betas[j].append({4:1.});ns[j].append(0)
                            continue
                        assert av[h,2]
                        for j in range(2):
                            rr=valid_rows(ni,roleids[j],h);cc=ci[rr];cnt=np.bincount(cc,minlength=G);present=cnt>0;L=np.zeros(3)
                            if len(rr):
                                loss=yloss(Q[h,av[h]],rr,h)
                                for k,kid in enumerate(np.flatnonzero(av[h])):L[kid]=(np.bincount(cc,weights=loss[:,k],minlength=G)[present]/cnt[present]).mean()
                            beta=consonant(L,int(present.sum()),av[h]);betas[j].append(beta);ns[j].append(int(present.sum()))
                            vr=valid_rows(ni,roleids[2],h)
                            if len(vr):
                                qq=readout(beta)@np.nan_to_num(Q[h]);vl=yloss(qq[None,:],vr,h)[:,0]
                                relsum[j]+=np.bincount(ci[vr],weights=vl,minlength=G);reln[j]+=np.bincount(ci[vr],minlength=G)
                    beta_by[ni]=betas
                    for j in range(2):
                        for h in range(root_prefix):evidrecords.append(dict(year=year,seed=seed,tree=ti,node=ni,layer=layer,module=j,day=int(edges[h]),n_companies=ns[j][h],beta=betas[j][h]))
                reliabilities=[]
                for j in range(2):
                    mask=reln[j]>0;n=int(mask.sum());L=float((relsum[j,mask]/reln[j,mask]).mean()) if n else None
                    eps=float(np.sqrt(np.log(4/.05)/(2*n))) if n else None;r=max(0.,1-L-eps) if n else 0.;reliabilities.append(r)
                    calrecords.append(dict(year=year,seed=seed,tree=ti,layer=layer,module=j,n_companies=n,loss=L,epsilon=eps,reliability=r,eligible_company_record_intervals=int(reln[j].sum())))
                for ni in layernodes:
                    parent=0 if layer=='ancestor' else anc[ni];Q=candidates(ni,parent);av=np.isfinite(Q).all(2);result=np.full((len(METHODS),H,3),np.nan);aa=np.full((H,3),np.nan);mm=np.full((H,8),np.nan)
                    for h in range(root_prefix):
                        mass,K,R,active=combine([beta_by[ni][j][h] for j in range(2)],reliabilities,av[h]);alpha=readout(mass);aa[h]=alpha;mm[h]=0
                        for f,m in mass.items():mm[h,f]=m
                        result[0,h]=alpha@np.nan_to_num(Q[h])
                        lq=candidates(ni,parent,1)[h];valid=np.isfinite(lq).all(1);result[1,h]=lq[valid].mean(0)
                        result[2,h]=raw[ni][0][h] if av[h,0] else qnet[parent][2,h]
                        result[3,h]=raw[ni][2][h] if np.isfinite(raw[ni][2][h]).all() else qnet[parent][3,h]
                        result[4,h]=qnet[0][4,h]
                        if ni in mapping:
                            # Leaf identifiers and masses remain private; public reports aggregate.
                            mass_by[(ni,h)]=dict(conflict=K,residual=R,active=active)
                            erdiagnostics.append(dict(year=year,seed=seed,tree=ti,node=ni,day=int(edges[h]),conflict=K,residual=R,active=active,recent_weight=float(alpha[0]),old_weight=float(alpha[1]),ancestor_weight=float(alpha[2]),recent_available=bool(av[h,0]),recent_zero_D=bool(av[h,0] and Q[h,0,1]==0),ancestor_positive_D=bool(Q[h,2,1]>0),ER_positive_D=bool(result[0,h,1]>0)))
                    qnet[ni]=result;alpha_by[ni]=aa
                    if ni in mapping:
                        li=mapping[ni];seedq[:,li]=result;seedweights[li]=aa;seedmasses[li]=mm
                oobaudit.append(dict(year=year,seed=seed,tree=ti,layer=layer,oob_recent_companies=int(np.unique(ci[oob&recent]).size),group_counts=[len(g) for g in groups],nodes=len(layernodes),no_overlap=True,root_support_days=int(edges[root_prefix-1])))
            if 0 in mapping:
                li=mapping[0];seedq[:,li]=qnet[0];seedweights[li,:root_prefix]=[0,0,1];seedmasses[li,:root_prefix]=0;seedmasses[li,:root_prefix,4]=1
            for ni,li in mapping.items():
                leafinfo.append(dict(year=year,leaf=li+offset,seed=seed,tree=ti,node=ni,ancestor=anc[ni],n_features=len(feat[ni]),root_support_days=int(edges[root_prefix-1])))
            print('TREE',year,seed,ti,'support',edges[root_prefix-1],flush=True)
        curves=np.stack([np.stack([recurse(q) for q in method]) for method in seedq]);allcurves.append(curves);allq.append(seedq);allweights.append(seedweights);allmasses.append(seedmasses);offset+=len(cache['locations'])
    curves=np.concatenate(allcurves,axis=1);Q=np.concatenate(allq,axis=1);alpha=np.concatenate(allweights);mass=np.concatenate(allmasses);tr=np.concatenate(trainroutes,axis=1)
    support=np.isfinite(curves).all(axis=(0,1,3));prefix=int(np.argmax(~support)) if (~support).any() else H
    assert prefix>0
    np.savez_compressed(out/f'private/model_{year}.npz',edges=edges,curves=curves,q=Q,alpha=alpha,mass=mass,methods=METHODS,common_support_days=edges[prefix-1])
    csv(out/f'private/leaves_{year}.csv',leafinfo);pd.DataFrame(supportrecords).to_parquet(out/f'private/support_{year}.parquet',index=False);js(out/f'private/evidence_{year}.json',evidrecords)
    pd.DataFrame(erdiagnostics).to_parquet(out/f'private/ER_diagnostics_{year}.parquet',index=False)
    ed=pd.DataFrame(erdiagnostics)
    public=ed.groupby(['year','day']).agg(leaves=('active','size'),active_modules=('active','mean'),mean_conflict=('conflict','mean'),max_conflict=('conflict','max'),mean_ancestor_weight=('ancestor_weight','mean'),recent_zero_D=('recent_zero_D','sum'),ER_positive_D=('ER_positive_D','sum')).reset_index()
    public['zero_recent_but_positive_ancestor_and_ER']=[int((g.recent_zero_D & g.ancestor_positive_D & g.ER_positive_D).sum()) for _,g in ed.groupby(['year','day'])]
    csv(out/'results/ER_diagnostics.csv',public)
    csv(out/'results/reliability.csv',calrecords);csv(out/'results/oob_support.csv',oobaudit)
    support_df=pd.DataFrame(supportrecords);summary=support_df.groupby(['year','layer','source','day']).agg(nodes=('available','size'),available=('available','sum'),median_companies=('at_risk_companies','median'),mean_companies=('at_risk_companies','mean'),min_companies=('at_risk_companies','min'),max_companies=('at_risk_companies','max')).reset_index();csv(out/'results/training_support_summary.csv',summary)
    js(out/'audit/fit.json',dict(status='passed',year=year,training_rows=len(rows),training_companies=G,trees=96,leaves=offset,common_support_days=float(edges[prefix-1]),max_AJ_reproduction_error=maxaj,no_forest_training_in_this_stage=True,seconds=time.time()-started))
    return curves,edges,prefix,tr,alpha,testmeta
