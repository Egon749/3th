import argparse,json,hashlib
from pathlib import Path
from run import digest,js
p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--previous',type=Path,required=True);p.add_argument('--stage',choices=['before','after'],required=True);a=p.parse_args()
roots=json.loads((a.previous/'private/preservation_after.json').read_text())['roots']
roots.update(previous_symmetric_run=str(a.previous),previous_symmetric_source=str(a.previous.parent/'repo/research/er_symmetric'))
records=[];cache={}
for label,root in roots.items():
 assert Path(root).exists(),root
 for f in sorted(Path(root).rglob('*')):
  if not f.is_file():continue
  k=str(f.resolve())
  if k not in cache:cache[k]=digest(f)
  records.append(dict(root=label,path=str(f.relative_to(root)),bytes=f.stat().st_size,sha256=cache[k]))
if a.stage=='after':assert records==json.loads((a.run/'private/preservation_before.json').read_text())['records'],'Protected inputs or outputs changed'
fingerprint=hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest()
js(a.run/f'private/preservation_{a.stage}.json',dict(roots=roots,records=records))
js(a.run/f'audit/preservation_{a.stage}.json',dict(status='passed',files=len(records),unique_files=len(cache),fingerprint=fingerprint,unchanged=a.stage=='after'))
print(a.stage,len(records),fingerprint,flush=True)
