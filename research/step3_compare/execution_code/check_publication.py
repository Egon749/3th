"""Audit the staged Step 3 payload against the user-approved public scope."""
from pathlib import Path
import argparse
import ast
import csv
import hashlib
import json
import subprocess
import tempfile

BASE='984cf7b85f93c37dd4c0eb2de49a76f89aaa8f0b'
PATCH_HASH='1f0ad1f89e7d721050a22c6fd7309b867c47a3f4d923ee91889c45dd476ffcc6'
OUT=Path('research/step3_compare')
RECORDS={str(OUT/n) for n in ['public_delivery_manifest.json','publication_scope_check.json']}


def git(*args):
    return subprocess.check_output(['git',*args])


def main(write):
    assert git('rev-parse','HEAD').decode().strip()==BASE
    patch=Path('research/patches/fdrsf_step3.patch')
    assert hashlib.sha256(patch.read_bytes()).hexdigest()==PATCH_HASH
    git('apply','--reverse','--check',str(patch))
    git('diff','--cached','--exit-code','--','models','research/allweeks_results','research/phase_compare','research/step2_results','research/step2_compare')
    source={line[6:] for line in patch.read_text().splitlines() if line.startswith('+++ b/')}
    # Recreate exactly the supplied source patch in a temporary code-only directory.
    # This also detects edits outside the patch hunks without touching the real checkout.
    with tempfile.TemporaryDirectory(prefix='fdrsf-step3-source-check-') as tmp:
        temp=Path(tmp)
        subprocess.run(['git','init','-q',str(temp)],check=True)
        for name in source:
            assert not Path(name).is_absolute() and '..' not in Path(name).parts,name
            old=subprocess.run(['git','show',BASE+':'+name],capture_output=True)
            if old.returncode==0:
                target=temp/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(old.stdout)
        subprocess.run(['git','apply','--check',str(patch.resolve())],cwd=temp,check=True)
        subprocess.run(['git','apply',str(patch.resolve())],cwd=temp,check=True)
        for name in source:
            assert (temp/name).read_bytes()==Path(name).read_bytes(),'Source differs from supplied patch: '+name
    names=set(git('diff','--cached','--name-only','-z').decode().split('\0'))-{''}
    assert source<=names
    files=[]
    schemas={}
    forbidden={'code','company_id','firm_id','stock_code','ticker','row_id','sample_id','landmark','observed_at','input_index'}
    for name in sorted(names):
        p=Path(name)
        assert 'private' not in p.parts and p.name!='delisting_types.csv',name
        assert not name.startswith('research/step3_regression/'),name
        assert not p.name.startswith(('predictions_','scores_','cohorts_','member_')),name
        assert p.suffix not in {'.npz','.parquet','.pkl','.pickle','.joblib'},name
        assert name in source or name==str(patch) or name.startswith(('research/step3_results/','research/step3_compare/')),name
        b=git('show',':'+name)
        assert b==p.read_bytes(),'Unstaged content changed: '+name
        if p.suffix=='.py':ast.parse(b,filename=name)
        if p.suffix=='.csv':
            cols=next(csv.reader(b.decode().splitlines()))
            assert not forbidden.intersection(cols),name
            schemas[name]=cols
        if name not in RECORDS:files.append(dict(path=name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()))
    if write:
        assert not names.intersection(RECORDS)
        values={
            'public_delivery_manifest.json':dict(status='passed',excluded_self_records=sorted(RECORDS),files=files),
            'publication_scope_check.json':dict(status='passed',base_commit=BASE,patch_sha256=PATCH_HASH,
                public_files=len(names|RECORDS),payload_files=len(files),forbidden_payloads_found=[],protected_published_paths_unchanged=True,
                source_matches_applied_patch=True,
                csv_headers=schemas,company_week_columns='Aggregated metric values; no company identifiers')}
        for name,v in values.items():
            with (OUT/name).open('x') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
    else:
        assert RECORDS<=names
        assert json.loads((OUT/'public_delivery_manifest.json').read_text())['files']==files
        assert json.loads((OUT/'publication_scope_check.json').read_text())['public_files']==len(names)
    print(json.dumps(dict(status='passed',staged_files=len(names),payload_files=len(files),private_files=0)))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--write',action='store_true')
    main(ap.parse_args().write)
