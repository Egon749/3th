"""User entrypoint: selftest, isolated Slurm submission, or audited completion."""
import argparse,datetime,json,os,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]

def execute(command,logs,tag):
 n=0
 while True:
  path=logs/f'{tag}_{n}.log'
  if not path.exists():break
  n+=1
 with path.open('x') as f:
  q=subprocess.run(command,cwd=REPO,text=True,stdout=f,stderr=subprocess.STDOUT)
 if q.returncode:raise RuntimeError(f'Command failed with {q.returncode}; preserved log: {path}')
 print('PASSED',tag,flush=True)

def main():
 p=argparse.ArgumentParser();s=p.add_subparsers(dest='command',required=True)
 c=s.add_parser('selftest');c.add_argument('--output',required=True,type=Path)
 for name in ['submit','finish']:
  c=s.add_parser(name);c.add_argument('--run',required=True,type=Path)
 a=p.parse_args();python=[sys.executable,'-B']
 if a.command=='selftest':
  subprocess.run(python+[str(HERE/'run.py'),'selftest','--output',str(a.output)],cwd=REPO,check=True);return
 for k in ['V1_ROOT','PREVIOUS_SAFE']:
  if not os.environ.get(k):raise ValueError(k+' must name authorized private inputs')
 root=a.run.resolve();logs=REPO/'logs';logs.mkdir(exist_ok=True)
 if a.command=='submit':
  subprocess.run(python+[str(HERE/'submit.py'),'--run',str(root)],cwd=REPO,check=True)
  jobs=json.loads((root/'audit/slurm_submissions.json').read_text());finals=[j['job_id'] for j in jobs if j['stage']=='finalize'];env=dict(os.environ,CURVE_RUN=str(root))
  q=subprocess.run(['sbatch','--parsable','-J','EC_finish','--dependency=afterok:'+':'.join(finals),'research/er_curve/finish.slurm'],cwd=REPO,env=env,text=True,capture_output=True,check=True)
  with (root/'audit/finish_submission.json').open('x') as f:json.dump(dict(job_id=q.stdout.strip().split(';')[0],submitted_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),f,indent=2)
  print('Final audit/report job:',q.stdout.strip());return
 # Re-entering completion verifies existing results; it never overwrites or refits.
 steps=[('independent_audit','audit.py',['--v1-root',os.environ['V1_ROOT'],'--previous',os.environ['PREVIOUS_SAFE']]),
        ('comparison_check','compare.py',['--v1-root',os.environ['V1_ROOT']]),
        ('loss_decomposition_check','decompose_loss.py',['--v1-root',os.environ['V1_ROOT']]),
        ('slurm_record_check','job_records.py',[]),
        ('preservation_after','preserve.py',['--previous',os.environ['PREVIOUS_SAFE'],'--stage','after']),
        ('report_check','report.py',[])]
 for name,script,args in steps:
  marker=root/('compare/comparison_check.json' if name=='comparison_check' else f'audit/{name}.json')
  if not marker.exists():execute(python+[str(HERE/script),'--run',str(root),*args],logs,'entrypoint_'+name)
  assert json.loads(marker.read_text())['status']=='passed'
 sys.path.insert(0,str(HERE));from common import digest,js
 for f in json.loads((root/'audit/code_before_fit.json').read_text())['files']:assert digest(REPO/f['path'])==f['sha256'],'Fitting source changed'
 before=json.loads((root/'audit/preservation_before.json').read_text());after=json.loads((root/'audit/preservation_after.json').read_text());assert before['fingerprint']==after['fingerprint']
 target=root/'audit/full_pipeline_entrypoint.json'
 if not target.exists():js(target,dict(status='passed',entrypoint='research/er_curve/reproduce.sh finish',completed_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),all_existing_markers_checked=True,fit_code_unchanged=True))
 print('FULL PIPELINE ENTRYPOINT PASSED',flush=True)

if __name__=='__main__':main()
