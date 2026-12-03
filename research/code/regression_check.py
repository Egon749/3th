"""Regression check on the real frozen inputs (steps 2 and 3).

1. Refit one year with the current code using each reference run's own protocol (frozen first-landmark run,
   step-1 all_global run, and any --refit runs such as the step-2 variants) and compare every leaf product
   (model, routes, cohorts, solver, leaves) with that run byte for byte.
2. Compare private week scores of methods whose computation a later step does not change:
   step2_leaf  : Recent, Pooled, Fixed, B-grid, B-native, V1_Evidence identical to all_global
   step2_shift : Recent and the three baselines identical
   step2_season and every step3_* run: the three baselines identical
Any difference stops with a non-zero exit. Usage (from research/):
  python -B code/regression_check.py --v1-root V1 --frozen-run validation_full --allg-run allweeks_all_global \\
      --work step3_regression --refit step2_season --refit step2_shift --step2-root . --step3-root .
"""
from core import *
import argparse,filecmp,sys

def same_npz(a,b):
    a,b=loadnp(a),loadnp(b);bad=[]
    if sorted(a)!=sorted(b):return [f'keys {sorted(set(a)^set(b))}']
    for k in a:
        x,y=a[k],b[k]
        if x.dtype!=y.dtype or x.shape!=y.shape or not np.array_equal(x,y,equal_nan=x.dtype.kind=='f'):bad.append(k)
    return bad

def fit_products(new,ref,year):
    issues={}
    for f in [f'model_{year}.npz',f'routes_{year}.npz']:
        bad=same_npz(new/'private'/f,ref/'private'/f)
        if bad:issues[f]=bad
    for f in [f'solver_{year}.csv',f'leaves_{year}.csv']:
        if not filecmp.cmp(new/'private'/f,ref/'private'/f,shallow=False):issues[f]='bytes differ'
    a=pd.read_parquet(new/f'private/cohorts_{year}.parquet');b=pd.read_parquet(ref/f'private/cohorts_{year}.parquet')
    if not (list(a.columns)==list(b.columns) and a.equals(b)):issues[f'cohorts_{year}.parquet']='differ'
    return issues

STEP3=['step3_exact_both','step3_exact_recovery','step3_exact_mix','step3_shift_exact_mix','step3_shift_exact_recovery','step3_typed','step3_shift_typed']
OPTIONAL={'step3_typed','step3_shift_typed'}   # only when delisting types exist

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--v1-root',type=Path,required=True);ap.add_argument('--frozen-run',type=Path,required=True)
    ap.add_argument('--allg-run',type=Path,required=True);ap.add_argument('--work',type=Path,required=True);ap.add_argument('--year',type=int,default=2024)
    ap.add_argument('--refit',type=Path,action='append',default=[],help='additional completed run to refit with its own protocol')
    ap.add_argument('--step2-root',type=Path,default=None);ap.add_argument('--step3-root',type=Path,default=None);a=ap.parse_args()
    if a.work.exists() and any(a.work.iterdir()):raise SystemExit('work directory must be new or empty')
    from prepare import run as prepare
    from fit_leaves import run as fit
    report=dict(year=a.year,fit={},scores={})
    for ref in [a.frozen_run,a.allg_run,*a.refit]:
        p=json.loads((ref/'config/protocol.json').read_text());name=ref.resolve().name;out=a.work/name
        for d in ['config','private','results','audit']:(out/d).mkdir(parents=True,exist_ok=True)
        prepare(a.v1_root,out,p.get('sampling','first'),p.get('evidence','interval'),p.get('season','none'),p.get('season_causes','both'),
                (ref/'private/delisting_types.csv') if p.get('season_causes')=='typed' else None)
        fit(out,a.year)
        report['fit'][name]=dict(reference=str(ref.resolve()),issues=fit_products(out,ref,a.year))
        print('fit',name,'identical' if not report['fit'][name]['issues'] else report['fit'][name]['issues'],flush=True)
    base=['B-grid','B-native','V1_Evidence'];plan={}
    if a.step2_root is not None:plan.update({a.step2_root/'step2_leaf':['Recent','Pooled','Fixed',*base],a.step2_root/'step2_shift':['Recent',*base],a.step2_root/'step2_season':base})
    if a.step3_root is not None:plan.update({a.step3_root/n:base for n in STEP3})
    years=json.loads((a.allg_run/'config/protocol.json').read_text())['years']
    for path,methods in plan.items():
        name=path.name
        if not (path/'private').exists():
            report['scores'][name]='skipped: not run' if name in OPTIONAL else 'missing';continue
        diff=[]
        for y in years:
            for m in methods:
                x=pd.read_parquet(path/f'private/scores_{y}_{m}.parquet');z=pd.read_parquet(a.allg_run/f'private/scores_{y}_{m}.parquet')
                if not x.equals(z):diff.append(f'{y}:{m}')
        report['scores'][name]=dict(methods=methods,differences=diff);print('scores',name,'identical' if not diff else diff,flush=True)
    ok=all(not v['issues'] for v in report['fit'].values()) and all((isinstance(v,dict) and not v['differences']) or (isinstance(v,str) and v.startswith('skipped')) for v in report['scores'].values())
    report['status']='passed' if ok else 'failed';savejson(a.work/'regression_check.json',report)
    print('REGRESSION',report['status'],flush=True)
    if not ok:sys.exit(1)

if __name__=='__main__':main()
