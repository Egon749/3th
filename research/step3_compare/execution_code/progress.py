"""Bounded read-only progress snapshot; no company records are read."""
from pathlib import Path
import json

r=Path(__file__).resolve().parent.parent
s=json.loads((r/'audit/slurm_latest.json').read_text())
jobs=json.loads((r/'audit/job_submission.json').read_text())['jobs']
summary=dict(status=s['status'],failure=s['failure'],completed=[],running=[],pending=0)
for j in jobs:
    a=s['jobs'].get(j['job_id'],{})
    state=a.get('JobState','unknown')
    item=dict(variant=j['variant'],job=j['job_id'],runtime=a.get('RunTime'),state=state)
    if state=='COMPLETED':summary['completed'].append(item)
    elif state=='PENDING':summary['pending']+=1
    else:
        log=r/'repo/research/logs'/f"step3_s3_{j['variant']}_{j['job_id']}.log"
        lines=log.read_text(errors='replace').splitlines() if log.exists() else []
        points=[x.split(' {')[0] for x in lines if x.startswith(('SCORED','VERIFIED','REGRESSION','SOLVER','Phase','Leaf estimates'))]
        item['recent_progress']=points[-3:]
        item['score_count']=sum(x.startswith('SCORED') for x in lines)
        if j['variant']!='compare':
            base=r/'repo/research'/('step3_'+j['variant'])
            item['expansion_files']=len(list((base/'private').glob('expansion_*.npz')))
        summary['running'].append(item)
print(json.dumps(summary,ensure_ascii=False))
