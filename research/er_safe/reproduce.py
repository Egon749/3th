"""Submit an isolated run, or verify existing year jobs and finish their audit."""
import argparse,datetime,hashlib,json,os,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]


def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def call(args,env):return subprocess.run(args,cwd=REPO,env=env,text=True,check=True,capture_output=True)
def save(p,obj):
    with p.open('x') as f:json.dump(obj,f,indent=2)

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--finish-existing',action='store_true');a=p.parse_args()
    out=a.run.resolve();env=dict(os.environ,SAFE_RUN=str(out))
    for name in ['V1_ROOT','PREVIOUS_SYMMETRIC']:assert env.get(name),name+' must identify authorized private inputs'
    (REPO/'logs').mkdir(exist_ok=True)
    if not a.finish_existing:
        out.mkdir(exist_ok=False);(out/'audit').mkdir();(out/'private').mkdir()
        for args in [[sys.executable,'-B',str(HERE/'run.py'),'selftest','--output',str(out/'audit/selftest.json')],
                     [sys.executable,'-B',str(HERE/'preserve.py'),'--run',str(out),'--previous',env['PREVIOUS_SYMMETRIC'],'--stage','before']]:
            q=call(args,env);print(q.stdout,flush=True)
        files=sorted(HERE.rglob('*.py'))+sorted(HERE.glob('*.slurm'))+[HERE/'protocol.json']
        save(out/'audit/code_before_fit.json',dict(created_at_utc=now(),files=[dict(path=str(f.relative_to(REPO)),sha256=hashlib.sha256(f.read_bytes()).hexdigest()) for f in files]))
        submissions=[]
        for year in [2023,2024,2025]:
            q=call(['sbatch','--parsable','-J',f'SAFE_{year}','research/er_safe/run_safe.slurm',str(year)],env)
            job=q.stdout.strip().split(';')[0];submissions.append(dict(year=year,job_id=job,submitted_at_utc=now()))
        save(out/'audit/slurm_submissions.json',submissions)
    else:
        submissions=json.loads((out/'audit/slurm_submissions.json').read_text())
        for record in submissions:
            assert json.loads((out/f'year_{record["year"]}/audit/full_entrypoint.json').read_text())['status']=='passed'
        for f in json.loads((out/'audit/code_before_fit.json').read_text())['files']:
            assert hashlib.sha256((REPO/f['path']).read_bytes()).hexdigest()==f['sha256']
    command=['sbatch','--parsable','-J','SAFE_compare','--dependency=afterok:'+':'.join(r['job_id'] for r in submissions),'research/er_safe/finish.slurm']
    q=call(command,env);job=q.stdout.strip().split(';')[0]
    save(out/'audit/compare_submission.json',dict(job_id=job,submitted_at_utc=now(),finish_existing=a.finish_existing))
    print(json.dumps(dict(year_jobs=submissions,finish_job=job,output=str(out)),indent=2),flush=True)

if __name__=='__main__':main()
