"""Submit exactly the three requested variants and their afterok comparison."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent.parent
research = root / 'repo/research'
before = json.loads((root / 'audit/frozen_inputs_before.json').read_text())
assert before['status'] == 'passed'
rules = json.loads((root / 'audit/pre_run.json').read_text())
assert hashlib.sha256((research / 'patches/fdrsf_step2.patch').read_bytes()).hexdigest() == rules['patch_sha256']
assert hashlib.sha256((research / 'README_ZH.md').read_bytes()).hexdigest() == rules['rules_sha256']
for name in ['step2_leaf', 'step2_shift', 'step2_season', 'step2_compare', 'step2_selftest', 'step2_regression']:
    p = research / name
    assert not p.exists() or not any(p.iterdir()), p
env = dict(os.environ, FROZEN_RUN='/home/lemon/LLMworkspace/fdrsf_parameter_evidence_full_comparison_v1_20261202/validation_full',
           ALLG_RUN='/home/lemon/LLMworkspace/fdrsf_allweeks_step1_20261203/repo/research/allweeks_all_global')
env['V1_ROOT'] = env['FROZEN_RUN'] + '/private/input_v1'
(research / 'logs').mkdir(exist_ok=True)
record = dict(timestamp_utc=datetime.now(timezone.utc).isoformat(), cwd=str(research),
              environment={k:env[k] for k in ['FROZEN_RUN','V1_ROOT','ALLG_RUN']}, jobs=[])
path = root / 'audit/job_submission.json'
assert not path.exists(), path
for variant in ['leaf', 'shift', 'season', 'compare']:
    command = ['sbatch', '--parsable', '-J', 's2_' + variant]
    if variant == 'compare':
        command += ['--dependency=afterok:' + ':'.join(j['job_id'] for j in record['jobs'])]
    command += ['run_step2.slurm', variant]
    p = subprocess.run(command, cwd=research, env=env, text=True, capture_output=True)
    if p.returncode:
        record['submission_error'] = dict(command=command, returncode=p.returncode, stderr=p.stderr)
        path.write_text(json.dumps(record, indent=2) + '\n')
        raise SystemExit(p.stderr)
    job = p.stdout.strip().split(';')[0]
    assert job.isdigit(), p.stdout
    record['jobs'].append(dict(variant=variant, job_id=job, command=command,
                              stdout=p.stdout, stderr=p.stderr))
    path.write_text(json.dumps(record, indent=2) + '\n')
    print(variant, job, flush=True)
