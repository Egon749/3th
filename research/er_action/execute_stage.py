"""Capture each attempt even when Slurm accounting is disabled."""
import os,sys,json,time,subprocess
from pathlib import Path
from datetime import datetime,timezone
args=sys.argv[1:];root=Path(args[args.index('--run')+1]);stage=args[0]
year=args[args.index('--year')+1] if '--year' in args else 'all'
job=os.environ.get('SLURM_JOB_ID','local_'+str(os.getpid()))
start=datetime.now(timezone.utc).isoformat();tick=time.monotonic()
p=subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('driver.py')),*args])
record=dict(stage=stage,year=year,job_id=job,start_utc=start,end_utc=datetime.now(timezone.utc).isoformat(),seconds=time.monotonic()-tick,exit_code=p.returncode,status='passed' if p.returncode==0 else 'failed')
folder=root/'audit/jobs';folder.mkdir(exist_ok=True)
with (folder/f'{stage}_{year}_{job}.json').open('x') as f:json.dump(record,f,indent=2)
sys.exit(p.returncode)
