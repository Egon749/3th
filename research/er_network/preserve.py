import argparse,json,hashlib,time
from pathlib import Path
from run import digest,js
p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--stage',choices=['before','after'],required=True);a=p.parse_args()
old=Path('/home/lemon/LLMworkspace/fdrsf_step3_20261203/repo/research');roots=json.loads((old/'step3_compare/run_records/protected_products_before.json').read_text())['roots']
for variant in ['exact_both','exact_recovery','exact_mix','shift_exact_mix','shift_exact_recovery','typed','shift_typed','compare_all','compare_2024on','selftest','regression']:
 roots['step3_'+variant]=str(old/('step3_'+variant))
records=[];cache={}
for name,root in roots.items():
 for f in sorted(Path(root).rglob('*')):
  if not f.is_file():continue
  real=f.resolve();key=str(real)
  if key not in cache:cache[key]=digest(f)
  records.append(dict(root=name,path=str(f.relative_to(root)),bytes=f.stat().st_size,sha256=cache[key]))
fingerprint=hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest();result=dict(stage=a.stage,files=len(records),unique_files=len(cache),fingerprint=fingerprint,records=records,roots=roots)
if a.stage=='after':
 before=json.loads((a.run/'private/preservation_before.json').read_text());assert before['records']==records,'Frozen products changed'
js(a.run/f'private/preservation_{a.stage}.json',result)
js(a.run/f'audit/preservation_{a.stage}.json',dict(status='passed',files=len(records),unique_files=len(cache),fingerprint=fingerprint,all_frozen_products_unchanged=(a.stage=='after')))
print('PRESERVATION',a.stage,len(records),len(cache),fingerprint,flush=True)
