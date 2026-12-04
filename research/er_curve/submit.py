"""Submit to new output only; prepared mode resumes preflight, never overwrites jobs."""
import argparse,datetime,hashlib,json,os,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
def save(p,obj):
 with p.open('x') as f:json.dump(obj,f,indent=2)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def call(cmd,env):return subprocess.run(cmd,cwd=REPO,env=env,text=True,check=True,capture_output=True)
def main():
 p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--prepared',action='store_true');a=p.parse_args()
 out=a.run.resolve();env=dict(os.environ,CURVE_RUN=str(out),PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
 for key in ['V1_ROOT','PREVIOUS_SAFE']:assert env.get(key),key+' is required'
 (REPO/'logs').mkdir(exist_ok=True)
 if not a.prepared:
  out.mkdir(exist_ok=False);(out/'audit').mkdir();(out/'private').mkdir()
  for cmd in [[sys.executable,'-B',str(HERE/'run.py'),'selftest','--output',str(out/'audit/selftest.json')],
              [sys.executable,'-B',str(HERE/'preserve.py'),'--run',str(out),'--previous',env['PREVIOUS_SAFE'],'--stage','before']]:
   print(call(cmd,env).stdout,flush=True)
 for name in ['selftest','preservation_before']:
  assert json.loads((out/f'audit/{name}.json').read_text())['status']=='passed'
 assert not (out/'contexts').exists() and not (out/'audit/slurm_submissions.json').exists()
 files=[HERE/n for n in ['common.py','evidence.py','network.py','run.py','protocol.json','selftest.py','preserve.py','run_context.slurm','run_year.slurm','submit.py']]
 files+=sorted((REPO/'research/er_safe/training').rglob('*.py'))
 files+=[REPO/'research/er_safe/mixture.py',REPO/'research/code/core.py',REPO/'research/vendor/exact_decomposition.py',REPO/'research/vendor/frozen_scoring.py']
 save(out/'audit/code_before_fit.json',dict(created_at_utc=now(),files=[dict(path=str(f.relative_to(REPO)),sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in files]))
 jobs=[]
 try:
  for year in [2023,2024,2025]:
   ids=[]
   for fold in [-1,0,1,2,3,4]:
    name=f'EC_{year}_{"full" if fold<0 else "f"+str(fold)}'
    q=call(['sbatch','--parsable','-J',name,'research/er_curve/run_context.slurm',str(year),str(fold)],env);j=q.stdout.strip().split(';')[0];ids.append(j)
    jobs.append(dict(year=year,fold=fold,stage='context',job_id=j,name=name,submitted_at_utc=now()))
   name=f'EC_{year}_final'
   q=call(['sbatch','--parsable','-J',name,'--dependency=afterok:'+':'.join(ids),'research/er_curve/run_year.slurm',str(year)],env)
   jobs.append(dict(year=year,stage='finalize',job_id=q.stdout.strip().split(';')[0],name=name,submitted_at_utc=now()))
 finally:save(out/'audit/slurm_submissions.json',jobs)
 print(json.dumps(jobs,indent=2),flush=True)
if __name__=='__main__':main()
