"""Whitelist-only public bundle; no private experiment files are read."""
from pathlib import Path
import json,hashlib,zipfile,argparse

def run(repo,destination):
    sources=[]
    for folder in ['er_protected','er_curve','er_safe','code','vendor']:
        for p in (repo/'research'/folder).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix in ['.py','.json','.md','.sh','.slurm','.txt']:
                sources.append(p)
    for folder in ['er_protected_compare','er_protected_results']:
        sources += [p for p in (repo/'research'/folder).rglob('*') if p.is_file()]
    sources += [p for p in (repo/'research/er_protected_delivery').iterdir() if p.is_file() and p.suffix in ['.py','.md','.sh']]
    sources=sorted(set(sources));records=[]
    for p in sources:
        relative=p.relative_to(repo)
        assert 'private' not in relative.parts and 'models' not in relative.parts
        assert p.suffix not in ['.npz','.parquet','.pkl','.pickle']
        data=p.read_bytes();records.append(dict(path=str(relative),bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    destination.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sources:z.write(p,p.relative_to(repo))
        z.writestr('bundle_manifest.json',json.dumps(dict(base_commit='89ad32ef50189f016fd35166391d7494fe5aad33',files=records,private_data_included=False),ensure_ascii=False,indent=2))
    with zipfile.ZipFile(destination) as z:
        assert z.testzip() is None
        manifest=json.loads(z.read('bundle_manifest.json'))
        for f in manifest['files']:assert hashlib.sha256(z.read(f['path'])).hexdigest()==f['sha256']
    sha=hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix('.sha256').write_text(sha+'  '+destination.name+'\n')
    print(json.dumps(dict(zip=str(destination),sha256=sha,entries=len(records)+1,bytes=destination.stat().st_size)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();run(a.repo,a.output)
