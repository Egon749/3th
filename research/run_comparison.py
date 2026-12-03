#!/usr/bin/env python3
"""One entry point. Full: private inputs; light: aggregate parameter and bootstrap replay."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('PYTHONDONTWRITEBYTECODE','1')
import argparse,sys,shutil
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'code')]
from core import *

def year_run(args):
    from fit_leaves import run as fit
    from score import run as score
    output,year=args;fit(output,year)
    for method in METHODS+['B-grid','B-native','V1_Evidence']:score(output,year,method)

def light(out):
    inputs=ROOT/'aggregate_input';checks=[]
    for y in [2023,2024,2025]:
        m=loadnp(inputs/f'parameters_{y}.npz');rebuilt=np.zeros_like(m['rates']);r=float(m['rho']);ae=0.
        for g in range(len(m['tau'])):
            if m['fallback'][g]:continue
            for h in range(len(m['edges'])):
                eo,en=m['E'][g,h];do,dn=m['d'][g,h]
                if en==0:continue
                rebuilt[0,g,h]=dn/en;rebuilt[1,g,h]=(do+dn)/(eo+en);rebuilt[2,g,h]=(dn+r*do)/(en+r*eo)
                f=continuous(eo,do,en,dn,r);rebuilt[3,g,h]=f['lam'];ae=max(ae,abs(f['a']-m['a'][g,h]))
        err=float(abs(rebuilt-m['rates']).max());assert err<1e-12 and ae<1e-10
        model=dict(m);model['rates']=rebuilt
        ts=np.unique(np.r_[0,m['edges'],m['tau']]);pe=0.
        for method in METHODS:pe=max(pe,float(abs(leaf_predict(model,method,ts)-leaf_predict(m,method,ts)).max()))
        assert pe<1e-10
        checks.append(dict(year=y,max_rate_error=err,max_a_error=ae,max_leaf_curve_error=pe))
    b=pd.read_parquet(ROOT/'results/bootstrap_aggregate_differences.parquet');saved=pd.read_csv(ROOT/'results/paired_differences.csv',dtype={'year':str});rows=[]
    for key,g in b.groupby(['year','months','reference','metric','state']):
        y,mo,ref,metric,state=key;lo,hi=np.quantile(g.difference,[.025,.975]);f=saved[(saved.year==y)&(saved.months==mo)&(saved.reference==ref)&(saved.metric==metric)&(saved.state==state)].iloc[0]
        assert max(abs(lo-f.CI_low),abs(hi-f.CI_high))<1e-12
        rows.append(dict(year=y,months=mo,reference=ref,metric=metric,state=state,CI_low=lo,CI_high=hi))
    csv(out/'parameter_replay.csv',checks);csv(out/'paired_interval_replay.csv',rows)
    savejson(out/'replay_checks.json',dict(status='passed',mode='light',leaf_parameters_recomputed=True,paired_intervals_recomputed=True,company_risk_sets_and_forest_scoring_recomputed=False,reason='Company records/routes retained in private; full mode requires original private inputs'))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=['full','light'],default='light');ap.add_argument('--v1-root',type=Path);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--workers',type=int,default=3)
    ap.add_argument('--sampling',choices=['first','all_global','all_leaf'],default='first',help='leaf training sample; first = frozen 2026-12-02 design')
    ap.add_argument('--evidence',choices=['interval','leaf','shift_leaf'],default='interval',help='compatibility unit for Evidence_param; step 2')
    ap.add_argument('--season',choices=['none','calendar','exact'],default='none',help='calendar: step-2 monthly factor; exact: step-3 half-month factor with exact day-level exposure')
    ap.add_argument('--season-causes',choices=['both','recovery','recovery_mix','typed'],default='both',help='with --season exact: which causes are seasonal')
    ap.add_argument('--delisting-types',type=Path,default=None,help='CSV code,delisting_type (trading/other); required by --season-causes typed');a=ap.parse_args()
    if a.season_causes!='both' and a.season!='exact':ap.error('--season-causes needs --season exact')
    if (a.season_causes=='typed')!=(a.delisting_types is not None):ap.error('--season-causes typed and --delisting-types go together')
    if (a.evidence!='interval' or a.season!='none') and a.sampling=='first':ap.error('--evidence/--season variants need --sampling all_global or all_leaf')
    out=a.output.resolve()
    if out.exists() and any(out.iterdir()):raise SystemExit('Output must be new or empty; existing products are protected')
    out.mkdir(parents=True,exist_ok=True)
    if a.mode=='light':light(out);return
    if a.v1_root is None:raise SystemExit('--v1-root required for full replay')
    frozen=ROOT/'audit/input_manifest.json'
    if frozen.exists():
        changed=[r['path'] for r in json.loads(frozen.read_text()) if not (a.v1_root/r['path']).exists() or sha(a.v1_root/r['path'])!=r['sha256']]
        if changed:raise SystemExit('Frozen input version mismatch: '+', '.join(changed))
    for d in ['config','input','private','results','audit','logs','figures','deliverables']:(out/d).mkdir(exist_ok=True)
    from prepare import run as prepare
    from verify import run as verify
    from summarize import run as summarize
    from analyze import run as analyze
    prepare(a.v1_root,out,a.sampling,a.evidence,a.season,a.season_causes,a.delisting_types)
    with ProcessPoolExecutor(max_workers=a.workers) as pool:list(pool.map(year_run,[(out,y) for y in [2023,2024,2025]]))
    verify(out);summarize(out);analyze(out)
    if a.sampling=='first':
        try:
            from report import run as report
            report(out)
        except ModuleNotFoundError:pass
    else:
        from phase_report import run as phase
        phase([('run',out)],out/'results/phase')
    changed=[r['path'] for r in json.loads((out/'audit/input_manifest.json').read_text()) if sha(a.v1_root/r['path'])!=r['sha256']]
    assert not changed
    savejson(out/'audit/full_entrypoint.json',dict(status='passed',mode='full',original_inputs_unchanged=True,**({} if a.sampling=='first' else {'sampling':a.sampling}),**({} if a.evidence=='interval' else {'evidence':a.evidence}),**({} if a.season=='none' else {'season':a.season}),**({} if a.season_causes=='both' else {'season_causes':a.season_causes})))

if __name__=='__main__':main()
