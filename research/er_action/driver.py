"""Registered stages: freeze inputs, compute evidence, develop gates, lock, score."""
from pathlib import Path
import argparse,hashlib,json,time,sys
from datetime import datetime,timezone
import numpy as np,pandas as pd
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from data_adapter import build_year,digest,js
sys.path.insert(0,str(HERE))  # data_adapter imports frozen sibling modules.
CFG=json.loads((HERE/'protocol.json').read_text())

def stamp():return datetime.now(timezone.utc).isoformat()
def preserve(root,protected,stage):
    roots=json.loads((protected/'private/preservation_after.json').read_text())['roots']
    roots.update(previous_protected_run=str(protected))
    for folder in ['er_protected','er_protected_compare','er_protected_results','er_protected_delivery']:
        roots['previous_'+folder]=str(protected.parent/'repo/research'/folder)
    records=[];seen={}
    for label,r in sorted(roots.items()):
        assert Path(r).is_dir(),r
        for p in sorted(Path(r).rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts:continue
            key=str(p.resolve())
            if key not in seen:seen[key]=digest(p)
            records.append(dict(root=label,path=str(p.relative_to(r)),bytes=p.stat().st_size,sha256=seen[key]))
    if stage=='after':assert records==json.loads((root/'private/preservation_before.json').read_text())['records'],'Old input or artifact changed'
    js(root/f'private/preservation_{stage}.json',dict(roots=roots,records=records))
    js(root/f'audit/preservation_{stage}.json',dict(status='passed',files=len(records),fingerprint=hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest(),unchanged=stage=='after'))
    print('PRESERVE',stage,len(records),flush=True)

def initialize(root,protected):
    root.mkdir(parents=True,exist_ok=False)
    for sub in ['audit','private','logs','cache']:(root/sub).mkdir()
    js(root/'audit/registered_protocol.json',dict(registered_at_utc=stamp(),protocol_sha256=digest(HERE/'protocol.json'),protocol=CFG,registry=json.loads((HERE/'experiment_registry.json').read_text())))
    from gates_selftest import run as run_selftests
    result=run_selftests();js(root/'audit/gates_selftest.json',result)
    names=['data_adapter.py','gates.py','gates_selftest.py','protocol.json','experiment_registry.json']
    js(root/'audit/cache_source_freeze.json',dict(frozen_at_utc=stamp(),files=[dict(path=n,sha256=digest(HERE/n)) for n in names]))
    old=protected/'compare';scores=pd.read_csv(old/'scores.csv');pairs=pd.read_csv(old/'paired_comparisons.csv')
    selected=scores[(scores.scope.astype(str)=='2025')&scores.months.eq(18)&scores.state.eq('R')&scores.method.isin(['Pooled_AJ','Protected_linear','Protected_ER_increment','Protected_linear_increment'])]
    signs=pairs[(pairs.scope.astype(str)=='2025')&pairs.months.isin([0,18])&pairs.state.eq('joint')&pairs.method.eq('Protected_ER_increment')&pairs.reference.eq('Protected_linear')]
    assert len(selected)==4 and len(signs)==2
    assert signs.loc[signs.months.eq(0),'difference'].item()>0 and signs.loc[signs.months.eq(18),'difference'].item()<0
    js(root/'audit/baseline_anchor_check.json',dict(status='passed',recovery_2025_18_months=selected.to_dict('records'),ER_increment_2025_joint=signs.to_dict('records'),read_only_previous_published_results=True))
    preserve(root,protected,'before')

def cache(root,v,curve,protected,y):
    freeze=json.loads((root/'audit/cache_source_freeze.json').read_text());assert all(digest(HERE/f['path'])==f['sha256'] for f in freeze['files'])
    build_year(v,curve,protected,root/f'cache/year_{y}',y,CFG['h_values'])
    print('CACHE_COMPLETE',y,flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['initialize','cache','develop','lock','evaluate','support','rule-states','case-example','compare','figures','preserve-after']);p.add_argument('--run',type=Path,required=True);p.add_argument('--v1-root',type=Path);p.add_argument('--curve-run',type=Path);p.add_argument('--protected-run',type=Path);p.add_argument('--year',type=int);a=p.parse_args()
    if a.stage=='initialize':initialize(a.run,a.protected_run)
    elif a.stage=='cache':cache(a.run,a.v1_root,a.curve_run,a.protected_run,a.year)
    elif a.stage=='develop':
        from select_gates import develop
        develop(a.run,a.year)
    elif a.stage=='lock':
        from select_gates import lock_all
        lock_all(a.run)
    elif a.stage=='evaluate':
        from evaluate import evaluate_year
        evaluate_year(a.v1_root,a.curve_run,a.protected_run,a.run/f'cache/year_{a.year}',a.run/f'year_{a.year}',a.year)
    elif a.stage=='support':
        from support_diagnostics import run_year
        run_year(a.v1_root,a.run/f'cache/year_{a.year}',a.run/f'year_{a.year}',a.year)
    elif a.stage=='case-example':
        from case_example import run
        run(a.run)
    elif a.stage=='rule-states':
        from rule_states import run_year
        run_year(a.run,a.year)
    elif a.stage=='compare':
        import importlib.util
        spec=importlib.util.spec_from_file_location('er_action_compare',HERE/'compare.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        module.run(a.run)
    elif a.stage=='figures':
        from make_figures import run
        run(a.run)
    else:preserve(a.run,a.protected_run,'after')

if __name__=='__main__':main()
