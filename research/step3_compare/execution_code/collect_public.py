"""Copy Step 3 aggregate deliverables from Lemon; never transfer private run products."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess


def main(local, remote):
    research = local/'repo/research'
    variants = ['exact_both','exact_recovery','exact_mix','shift_exact_mix','shift_exact_recovery','typed','shift_typed']
    allowed = {'.csv','.json','.md','.py','.txt','.svg','.png'}
    def copy(source, destination):
        destination.mkdir(parents=True, exist_ok=False)
        cmd = ['rsync','-a','--exclude=private/','--exclude=delisting_types.csv','--include=*/']
        for suffix in sorted(allowed):
            cmd.append('--include=*'+suffix)
        cmd += ['--exclude=*','lemon:'+source+'/',str(destination)+'/']
        subprocess.run(cmd,check=True)
    copy(remote+'/repo/research/step3_compare',research/'step3_compare')
    assert json.loads((research/'step3_compare/required_checks.json').read_text())['status'] == 'passed'
    for v in variants:
        for part in ['results','audit']:
            copy(remote+'/repo/research/step3_'+v+'/'+part,research/'step3_results'/v/part)
    files = []
    for folder in ['step3_compare','step3_results']:
        for p in sorted((research/folder).rglob('*')):
            if p.is_file():
                rel = p.relative_to(research)
                assert 'private' not in rel.parts and p.name != 'delisting_types.csv'
                assert not p.name.startswith(('predictions_','scores_','cohorts_','member_'))
                assert p.suffix in allowed
                files.append(dict(path=str(rel),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    with (local/'audit/public_transfer.json').open('x') as f:
        json.dump(dict(status='passed',company_records_transferred=False,files=files),f,indent=2)
        f.write('\n')
    print('Copied',len(files),'aggregate/verification files; private company products remain on Lemon')


if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--local-root',type=Path,required=True)
    ap.add_argument('--remote-root',required=True)
    a=ap.parse_args();main(a.local_root,a.remote_root)
