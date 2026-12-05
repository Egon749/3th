"""Independently compare the original run and a fresh ZIP entrypoint replay."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


def digest(path):
    with path.open('rb') as source:return hashlib.file_digest(source,'sha256').hexdigest()


def compare_npz(left,right):
    with np.load(left,allow_pickle=False) as a,np.load(right,allow_pickle=False) as b:
        assert a.files==b.files,(left.name,'keys')
        for key in a.files:
            x,y=a[key],b[key]
            assert x.dtype==y.dtype and x.shape==y.shape,(left.name,key,'type')
            equal=np.array_equal(x,y,equal_nan=True) if x.dtype.kind in 'fc' else np.array_equal(x,y)
            assert equal,(left.name,key,'values')


def run(original,replay,source_repo,replay_repo):
    original,replay,source_repo,replay_repo=map(Path,(original,replay,source_repo,replay_repo))
    assert original.resolve()!=replay.resolve()
    npz_count=parquet_count=csv_count=source_count=0
    cohorts=[(original,replay,True),(original/'exploratory_context',replay/'exploratory_context',False)]
    for old_root,new_root,is_main in cohorts:
      for y in (2023,2024,2025):
        a=old_root/f'year_{y}';b=new_root/f'year_{y}'
        old=json.loads((a/'audit/selection_locked.json').read_text())
        new=json.loads((b/'audit/selection_locked.json').read_text())
        assert old['selected']==new['selected'],(y,'selected configurations')
        for file in sorted((a/'private').glob('*.npz')):
            compare_npz(file,b/'private'/file.name);npz_count+=1
        for file in sorted((a/'private').glob('scores_*.parquet')):
            pd.testing.assert_frame_equal(pd.read_parquet(file),pd.read_parquet(b/'private'/file.name),check_exact=True)
            parquet_count+=1
        for part in ('verification','score_check','full_entrypoint',*(('support_diagnostics','rule_states') if is_main else ())):
            assert json.loads((b/f'audit/{part}.json').read_text())['status']=='passed'
    csv_roots=['compare','analysis',*[f'year_{y}/results' for y in (2023,2024,2025)],
               *[f'cache/year_{y}/results' for y in (2023,2024,2025)],'exploratory_context/compare',
               *[f'exploratory_context/year_{y}/results' for y in (2023,2024,2025)],
               *[f'exploratory_context/cache/year_{y}/results' for y in (2023,2024,2025)]]
    csv_records=[]
    for sub in csv_roots:
        a,b=original/sub,replay/sub
        expected={p.relative_to(a) for p in a.rglob('*.csv')}
        actual={p.relative_to(b) for p in b.rglob('*.csv')}
        assert expected==actual,(sub,'file set',expected^actual)
        for relative in sorted(expected):
            left,right=a/relative,b/relative
            if digest(left)!=digest(right):
                pd.testing.assert_frame_equal(pd.read_csv(left),pd.read_csv(right),check_exact=True)
            csv_records.append({'path':str(Path(sub)/relative),'original_sha256':digest(left),'replay_sha256':digest(right)})
            csv_count+=1
    source_records=[]
    for sub in ('er_action','er_action_context','er_curve','er_protected','er_safe','code','vendor'):
        a=source_repo/'research'/sub;b=replay_repo/'research'/sub
        for file in sorted(a.rglob('*')):
            if not file.is_file() or '__pycache__' in file.parts or file.suffix not in {'.py','.json','.md','.txt','.sh','.slurm'}:continue
            relative=file.relative_to(a)
            assert digest(file)==digest(b/relative),(sub,relative,'source changed after ZIP')
            source_records.append({'path':str(file.relative_to(source_repo)),'sha256':digest(file)})
            source_count+=1
    for name in ('case_example.md','results/case_example.json','results/case_curve.csv'):
        assert digest(original/'examples'/name)==digest(replay/'examples'/name),name
    old_pres=json.loads((original/'audit/preservation_after.json').read_text())
    new_pres=json.loads((replay/'audit/preservation_after.json').read_text())
    assert old_pres==new_pres and old_pres['unchanged']
    assert json.loads((replay/'compare/comparison_check.json').read_text())['status']=='passed'
    assert json.loads((replay/'exploratory_context/compare/comparison_check.json').read_text())['status']=='passed'
    inputs=json.loads((original/'private/preservation_before.json').read_text());checked={}
    for item in inputs['records']:
        file=Path(inputs['roots'][item['root']])/item['path']
        if file not in checked:checked[file]=digest(file)
        assert checked[file]==item['sha256'],('frozen original input changed',item['root'],item['path'])
    record={'status':'passed','checked_at_utc':datetime.now(timezone.utc).isoformat(),
            'original_run':str(original),'replay_run':str(replay),'replay_source':str(replay_repo),
            'source_files':source_count,'npz_archives':npz_count,'weekly_score_parquets':parquet_count,
            'aggregate_csvs':csv_count,'selected_configurations_exact':True,
            'prediction_arrays_exact':True,'weekly_scores_exact':True,'summary_values_exact':True,
            'anonymous_example_bytes_exact':True,'old_inputs_unchanged':True,
            'csv_records':csv_records,'source_records':source_records,
            'summary_zh':f'核对 {source_count} 份源码、{npz_count} 份模型/预测/分解归档、{parquet_count} 份逐周评分及 {csv_count} 张汇总 CSV，选定配置和全部数值完全一致；旧输入哈希不变。'}
    with (original/'audit/reproduction_check.json').open('x') as stream:json.dump(record,stream,indent=2,ensure_ascii=False)
    print(record['summary_zh'])
    return record


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('original','replay','source-repo','replay-repo'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();run(a.original,a.replay,a.source_repo,a.replay_repo)
