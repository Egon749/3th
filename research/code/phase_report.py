"""Scores stratified by annual-report phase, for one or several full-run output directories.

Phase of a landmark = months from the landmark date to the next annual-report deadline (30 April).
ST designation, removal and financial delisting decisions cluster after that deadline, so a leaf
estimator whose training sample sits at a different phase than the evaluation weeks is visible here.

Usage (from the repository root):
    python research/code/phase_report.py --run first=/path/frozen_full --run allg=/path/allweeks_global \
        --output phase_compare
Each run must be a completed `run_comparison.py --mode full` output (private/scores_*.parquet).
B-grid, B-native and V1_Evidence are frozen and identical across runs; they are read from the first run.
Weighting: 'company' = weeks averaged within company (year, code) then companies equal, as in the main
scoring; 'week' = every mature week equal. Paired intervals resample companies, models fixed.
"""
from core import *
import argparse,sys

BASELINES=['B-grid','B-native','V1_Evidence']
PHASES=['0-3','3-6','6-9','9-12']

def phase_months(landmark,month=4,day=30):
    t=pd.to_datetime(landmark)
    if getattr(t.dt,'tz',None) is not None:t=t.dt.tz_convert('Asia/Shanghai').dt.tz_localize(None)
    t=t.dt.normalize();deadline=pd.to_datetime(dict(year=t.dt.year,month=month,day=day))
    deadline=deadline.where(t<=deadline,pd.to_datetime(dict(year=t.dt.year+1,month=month,day=day)))
    return ((deadline-t).dt.days/30.4375).to_numpy()

def load(runs,years):
    frames=[];multi=len(runs)>1
    for i,(label,path) in enumerate(runs):
        path=Path(path)
        for y in years:
            for m in METHODS+(BASELINES if i==0 else []):
                f=path/f'private/scores_{y}_{m}.parquet'
                if not f.exists():
                    if m in METHODS:raise SystemExit(f'Missing {f}')
                    continue
                d=pd.read_parquet(f);d['method']=f'{label}:{m}' if multi and m in METHODS else m;frames.append(d)
    data=pd.concat(frames,ignore_index=True);data['year']=data.year.astype(int)
    for (y,mo),g in data.groupby(['year','months']):
        ids=None
        for m,h in g.groupby('method'):
            r=np.sort(h.row_id.to_numpy())
            if ids is None:ids=r
            assert np.array_equal(ids,r),f'Evaluation weeks differ across runs/methods: {y} {mo} {m}'
    return data

def company_table(data):
    cols=[f'{a}_{s}' for a in ['IBS','prediction','observed'] for s in STATES]
    g=data.groupby(['year','months','phase','method','code'])[cols]
    c=g.mean().reset_index();c['weeks']=g.size().to_numpy();return c

def table(df,index=True):
    try:return df.to_markdown(index=index)
    except ImportError:return '```\n'+df.to_string(index=index)+'\n```'

def run(runs,output,reference='B-grid',reps=1000,seed=20261202,deadline=(4,30),compare=(),years=None):
    output=Path(output)
    if output.exists() and any(output.iterdir()):raise SystemExit('Output must be new or empty; existing products are protected')
    output.mkdir(parents=True,exist_ok=True)
    cfg=json.loads((Path(runs[0][1])/'config/protocol.json').read_text());all_years=cfg['years'];years=all_years if years is None else [int(y) for y in years];assert set(years)<=set(all_years),years
    data=load(runs,years)
    ph=phase_months(data.landmark,*deadline);data['phase_months']=ph
    data['phase']=pd.cut(ph,[-1e-9,3,6,9,12.5],labels=PHASES,right=False).astype(str)
    assert (data.phase!='nan').all()
    methods=list(dict.fromkeys(data.method));pooled=data.assign(phase='all')
    data=pd.concat([data,pooled],ignore_index=True)
    comp=company_table(data)
    rows=[];cal=[];pairs=[];cpairs=[]
    for m,ref in compare:assert m in methods and ref in methods,(m,ref,methods)
    for (mo,ph_),cc in comp.groupby(['months','phase']):
        for year in [*years,'all']:
            g=cc if year=='all' else cc[cc.year==year]
            if not len(g):continue
            wk=data[(data.months==mo)&(data.phase==ph_)&((data.year==year) if year!='all' else True)]
            for m in methods:
                f=g[g.method==m];w=wk[wk.method==m]
                if not len(f):continue
                for s in STATES:
                    rows.append(dict(year=year,months=mo,phase=ph_,method=m,state=s,company=float(f[f'IBS_{s}'].mean()),week=float(w[f'IBS_{s}'].mean()),companies=len(f),weeks=len(w)))
                for s in ['D','R']:
                    pc,oc=f[f'prediction_{s}'].mean(),f[f'observed_{s}'].mean();pw,ow=w[f'prediction_{s}'].mean(),w[f'observed_{s}'].mean()
                    cal.append(dict(year=year,months=mo,phase=ph_,method=m,state=s,observed_company=oc,predicted_company=pc,O_over_E_company=oc/pc if pc>0 else np.nan,observed_week=ow,predicted_week=pw,O_over_E_week=ow/pw if pw>0 else np.nan,companies=len(f),weeks=len(w)))
            base=g[g.method==reference].set_index(['year','code']).sort_index()
            if not len(base):continue
            rng=np.random.default_rng(np.random.SeedSequence([seed,0 if year=='all' else int(year),int(mo),PHASES.index(ph_)+1 if ph_ in PHASES else 0]))
            draw=rng.integers(len(base),size=(reps,len(base)))
            for m in methods:
                if m==reference:continue
                f=g[g.method==m].set_index(['year','code']).loc[base.index]
                for s in STATES:
                    delta=f[f'IBS_{s}'].to_numpy()-base[f'IBS_{s}'].to_numpy();rep=delta[draw].mean(1);lo,hi=np.quantile(rep,[.025,.975])
                    pairs.append(dict(year=year,months=mo,phase=ph_,method=m,reference=reference,state=s,difference=float(delta.mean()),relative=float(delta.mean()/base[f'IBS_{s}'].mean()) if base[f'IBS_{s}'].mean()>0 else np.nan,CI_low=float(lo),CI_high=float(hi),companies=len(base)))
            # Pre-specified method-vs-method contrasts on the same company draws.
            for m,ref in compare:
                f=g[g.method==m].set_index(['year','code']).loc[base.index];b=g[g.method==ref].set_index(['year','code']).loc[base.index]
                for s in STATES:
                    delta=f[f'IBS_{s}'].to_numpy()-b[f'IBS_{s}'].to_numpy();rep=delta[draw].mean(1);lo,hi=np.quantile(rep,[.025,.975])
                    cpairs.append(dict(year=year,months=mo,phase=ph_,method=m,reference=ref,state=s,difference=float(delta.mean()),relative=float(delta.mean()/b[f'IBS_{s}'].mean()) if b[f'IBS_{s}'].mean()>0 else np.nan,CI_low=float(lo),CI_high=float(hi),companies=len(base)))
    scores=pd.DataFrame(rows);cal=pd.DataFrame(cal);pairs=pd.DataFrame(pairs)
    csv(output/'phase_scores.csv',scores);csv(output/'phase_calibration.csv',cal);csv(output/'phase_paired.csv',pairs)
    # Week counts by phase show which phases each horizon's mature set actually contains.
    mix=data[data.phase!='all'].groupby(['year','months','phase']).row_id.nunique().unstack('phase').reindex(columns=PHASES).fillna(0).astype(int)
    mix.reset_index().to_csv(output/'phase_mix.csv',index=False)
    scope='全部年度' if years==all_years else '、'.join(map(str,years))+' 年'
    md=['# 按年报相位分层的评分','',f'参照方法：{reference}。'+('' if years==all_years else f'评价年份：{"、".join(map(str,years))}。')+'相位 = landmark 到下一个 4 月 30 日的月数。公司等权 = 公司内先平均周、再公司等权。','',
        '## 各期限成熟样本的相位构成（周数）','',table(mix.reset_index(),index=False),'']
    for mo in sorted(scores.months.unique()):
        t=scores[(scores.year=='all')&(scores.months==mo)&(scores.state=='joint')].pivot(index='method',columns='phase',values='company').reindex(columns=[*PHASES,'all'])
        md+=[f'## {mo} 个月联合 IBS（{scope}合并，公司等权）','',table(t.round(4)),'']
        r=pairs[(pairs.year=='all')&(pairs.months==mo)&(pairs.state=='joint')].pivot(index='method',columns='phase',values='relative').reindex(columns=[*PHASES,'all'])
        md+=[f'## {mo} 个月联合 IBS 相对 {reference} 的变化（负值为改善）','',table((100*r).round(1).astype(str)+'%'),'']
        for s in ['D','R']:
            o=cal[(cal.year=='all')&(cal.months==mo)&(cal.state==s)].pivot(index='method',columns='phase',values='O_over_E_company').reindex(columns=[*PHASES,'all'])
            md+=[f'## {mo} 个月{"退市" if s=="D" else "恢复"} O/E（{scope}合并，公司等权）','',table(o.round(2)),'']
    if compare:
        cp=pd.DataFrame(cpairs);csv(output/'phase_compare_pairs.csv',cpairs)
        t=cp[(cp.year=='all')&(cp.phase=='all')&(cp.state=='joint')].copy();t['pair']=t.method+' − '+t.reference
        t=t[['months','pair','difference','relative','CI_low','CI_high','companies']];t['relative']=(100*t.relative).round(2).astype(str)+'%'
        md=md[:4]+[f'## 预先指定的配对比较（{scope}、全部相位，联合 IBS，负值为前者更好）','',table(t.round(6),index=False),'']+md[4:]
    (output/'phase_summary.md').write_text('\n'.join(md)+'\n')
    savejson(output/'phase_report.json',dict(status='passed',runs=[[l,str(Path(p).resolve())] for l,p in runs],reference=reference,bootstrap_reps=reps,bootstrap_seed=seed,**({} if years==all_years else {'years':years}),**({'compare':[list(c) for c in compare]} if compare else {}),deadline=f'{deadline[0]:02d}-{deadline[1]:02d}',phase_bins_months=PHASES,methods=methods,weeks=int(len(data[data.phase=='all']))))
    print('Phase report written to',output,flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run',action='append',required=True,help='label=path to a completed full-run output directory; repeatable')
    ap.add_argument('--output',type=Path,required=True);ap.add_argument('--reference',default='B-grid')
    ap.add_argument('--reps',type=int,default=1000);ap.add_argument('--seed',type=int,default=20261202)
    ap.add_argument('--years',type=int,nargs='+',default=None,help='evaluation years to include (default: all years of the first run)')
    ap.add_argument('--compare',action='append',default=[],help='method=reference paired contrast, e.g. leaf:Evidence_param=allg:Recent; repeatable')
    a=ap.parse_args();runs=[tuple(x.split('=',1)) for x in a.run]
    assert all(len(r)==2 for r in runs),'--run must be label=path'
    compare=[tuple(x.split('=',1)) for x in a.compare];assert all(len(c)==2 for c in compare),'--compare must be method=reference'
    run(runs,a.output,a.reference,a.reps,a.seed,compare=compare,years=a.years)
