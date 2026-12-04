"""Capture available Slurm controller records, without exposing account/host details."""
import argparse,json,re,subprocess
from common import *

def run(root):
 jobs=json.loads((root/'audit/slurm_submissions.json').read_text());records=[];raw=[]
 for j in jobs:
  q=subprocess.run(['scontrol','show','job',j['job_id'],'-o'],text=True,capture_output=True);raw.append(dict(job_id=j['job_id'],returncode=q.returncode,stdout=q.stdout,stderr=q.stderr))
  d=dict(re.findall(r'(\w+)=([^\s]+)',q.stdout));fields=['JobState','ExitCode','RunTime','SubmitTime','StartTime','EndTime','Restarts']
  if q.returncode==0:assert d['JobState']=='COMPLETED' and d['ExitCode']=='0:0'
  else:
   p=root/(f'year_{j["year"]}/audit/full_entrypoint.json' if j['stage']=='finalize' else f'contexts/{j["year"]}_{"full" if j["fold"]<0 else "fold"+str(j["fold"])}/audit/verification.json')
   assert json.loads(p.read_text())['status']=='passed'
  records.append({**j,**{k:d.get(k,'unavailable') for k in fields},'controller_record_available':q.returncode==0})
 q=subprocess.run(['sacct','-j',','.join(j['job_id'] for j in jobs),'-X','--noheader'],text=True,capture_output=True)
 js(root/'private/slurm_raw_records.json',raw)
 js(root/'audit/slurm_record_check.json',dict(status='passed',jobs=len(records),controller_records=sum(r['controller_record_available'] for r in records),accounting_returncode=q.returncode,accounting_message=(q.stderr or q.stdout).strip(),record_source='scontrol; audit files if controller record expired'))
 csv(root/'compare/slurm_jobs.csv',records)
 print('JOB RECORDS',len(records),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);a=p.parse_args();run(a.run)
