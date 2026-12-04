import argparse,json,hashlib
from pathlib import Path
from common import js,digest
p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--previous',type=Path,required=True);p.add_argument('--stage',choices=['before','after'],required=True);a=p.parse_args()
roots=json.loads((a.previous/'private/preservation_after.json').read_text())['roots'];roots.update(previous_safe_run=str(a.previous),previous_safe_source=str(a.previous.parent/'repo/research/er_safe'))
records=[];cache={}
for label,root in roots.items():
 assert Path(root).exists()
 for f in sorted(Path(root).rglob('*')):
  if not f.is_file():continue
  key=str(f.resolve())
  if key not in cache:cache[key]=digest(f)
  records.append(dict(root=label,path=str(f.relative_to(root)),bytes=f.stat().st_size,sha256=cache[key]))
if a.stage=='after':assert records==json.loads((a.run/'private/preservation_before.json').read_text())['records'],'Protected products changed'
fingerprint=hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest()
js(a.run/f'private/preservation_{a.stage}.json',dict(roots=roots,records=records));js(a.run/f'audit/preservation_{a.stage}.json',dict(status='passed',files=len(records),fingerprint=fingerprint,unchanged=a.stage=='after'))
print(a.stage,len(records),fingerprint,flush=True)
