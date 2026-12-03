"""Record live Slurm states; stop this experiment on any assertion or job failure."""
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import time

root = Path(__file__).resolve().parent.parent
jobs = json.loads((root / 'audit/job_submission.json').read_text())['jobs']
ids = [j['job_id'] for j in jobs]
terminal = {'COMPLETED', 'FAILED', 'CANCELLED', 'TIMEOUT', 'NODE_FAIL', 'OUT_OF_MEMORY', 'PREEMPTED', 'BOOT_FAIL', 'DEADLINE'}
states = {}; reason = None
while True:
    for job in jobs:
        ident = job['job_id']
        if states.get(ident, {}).get('JobState', '').split('+')[0] in terminal:
            continue
        p = subprocess.run(['scontrol', 'show', 'job', ident, '-o'], text=True, capture_output=True)
        if p.returncode:
            raise RuntimeError(p.stderr)
        fields = dict(x.split('=', 1) for x in p.stdout.split() if '=' in x)
        if states.get(ident, {}).get('JobState') != fields.get('JobState'):
            print(job['variant'], ident, fields.get('JobState'), fields.get('RunTime'), flush=True)
        states[ident] = fields
        log = root / ('repo/research/logs/step3_s3_' + job['variant'] + '_' + ident + '.log')
        if log.exists() and 'AssertionError' in log.read_text(errors='replace'):
            reason = dict(kind='assertion_failure', variant=job['variant'], job_id=ident, log=str(log))
        state = fields.get('JobState', '').split('+')[0]
        if state in terminal and (state != 'COMPLETED' or fields.get('ExitCode') != '0:0'):
            reason = reason or dict(kind='job_failure', variant=job['variant'], job_id=ident, state=state, exit_code=fields.get('ExitCode'))
    status = dict(timestamp_utc=datetime.now(timezone.utc).isoformat(), status='running', jobs=states, failure=reason)
    (root / 'audit/slurm_latest.json').write_text(json.dumps(status, indent=2) + '\n')
    if reason:
        active = [i for i in ids if states.get(i, {}).get('JobState','').split('+')[0] not in terminal]
        if active:
            cancel = subprocess.run(['scancel', *active], text=True, capture_output=True)
            status['cancellation'] = dict(job_ids=active, returncode=cancel.returncode, stdout=cancel.stdout, stderr=cancel.stderr)
        status['status'] = 'stopped_after_failure'
        (root / 'audit/slurm_final.json').write_text(json.dumps(status, indent=2) + '\n')
        print('STOPPED', json.dumps(reason), flush=True)
        raise SystemExit(1)
    if all(states.get(i, {}).get('JobState') == 'COMPLETED' for i in ids):
        status['status'] = 'completed'
        (root / 'audit/slurm_final.json').write_text(json.dumps(status, indent=2) + '\n')
        print('All requested Step 3 jobs completed', flush=True)
        break
    time.sleep(15)
