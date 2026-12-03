"""Submit the unchanged user-supplied Step 3 entry point once per fixed variant."""
from pathlib import Path
from datetime import datetime, timezone
import os
import hashlib
import json
import subprocess

root = Path(__file__).resolve().parent.parent
research = root / 'repo/research'
audit = root / 'audit'
pre = json.loads((audit / 'pre_run.json').read_text())
assert hashlib.sha256((research / 'patches/fdrsf_step3.patch').read_bytes()).hexdigest() == pre['patch_sha256']
assert hashlib.sha256((research / 'README_ZH.md').read_bytes()).hexdigest() == pre['rules_sha256']
assert json.loads((audit / 'frozen_inputs_before.json').read_text())['status'] == 'passed'
assert (audit / 'protected_products_before.json').is_file()
assert not (audit / 'job_submission.json').exists()
frozen = '/home/lemon/LLMworkspace/fdrsf_parameter_evidence_full_comparison_v1_20261202/validation_full'
env = os.environ.copy()
env.update(FROZEN_RUN=frozen, V1_ROOT=frozen + '/private/input_v1',
           ALLG_RUN='/home/lemon/LLMworkspace/fdrsf_allweeks_step1_20261203/repo/research/allweeks_all_global')
variants = ['exact_both', 'exact_recovery', 'exact_mix', 'shift_exact_mix', 'shift_exact_recovery']
types = json.loads((audit / 'delisting_type_source.json').read_text())
if types['typed_runs_enabled']:
    env['DELISTING_TYPES'] = str(root / 'private/delisting_types.csv')
    assert hashlib.sha256(Path(env['DELISTING_TYPES']).read_bytes()).hexdigest() == types['output_sha256']
    variants += ['typed', 'shift_typed']
else:
    env.pop('DELISTING_TYPES', None)
for n in [*['step3_' + v for v in variants], 'step3_selftest', 'step3_regression', 'step3_compare_all', 'step3_compare_2024on']:
    assert not (research / n).exists(), 'Output must be new: ' + n
jobs = []
record = dict(timestamp_utc=datetime.now(timezone.utc).isoformat(), cwd=str(research),
              environment={k:env[k] for k in ['FROZEN_RUN','V1_ROOT','ALLG_RUN','DELISTING_TYPES'] if k in env}, jobs=jobs,
              supplied_slurm_sha256=hashlib.sha256((research / 'run_step3.slurm').read_bytes()).hexdigest(),
              experiment_retries=0, original_entrypoint_unchanged=True)
def submit(variant, dependency=None):
    command = ['sbatch', '--parsable', '-J', 's3_' + variant]
    if dependency:
        command.append('--dependency=afterok:' + ':'.join(dependency))
    command += ['run_step3.slurm', variant]
    p = subprocess.run(command, cwd=research, env=env, text=True, capture_output=True)
    event = dict(variant=variant, command=command, stdout=p.stdout, stderr=p.stderr, returncode=p.returncode)
    if p.returncode:
        record['submission_failure'] = event
        (audit / 'job_submission.json').write_text(json.dumps(record, indent=2) + '\n')
        raise RuntimeError('Slurm submission failed; see job_submission.json')
    event['job_id'] = p.stdout.strip().split(';')[0]
    assert event['job_id'].isdigit(), 'Unrecognized Slurm receipt'
    jobs.append(event)
    (audit / 'job_submission.json').write_text(json.dumps(record, indent=2) + '\n')
    print(variant, event['job_id'], flush=True)
for variant in variants:
    submit(variant)
submit('compare', [j['job_id'] for j in jobs])
