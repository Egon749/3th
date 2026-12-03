"""Run the declared report-only sequence after all original Slurm jobs succeed."""
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT/'audit'
RESEARCH = ROOT/'repo/research'


def now():
    return datetime.now(timezone.utc).isoformat()


def main():
    final = json.loads((AUDIT/'slurm_final.json').read_text())
    assert final['status'] == 'completed' and final['failure'] is None
    cfg = json.loads((AUDIT/'job_submission.json').read_text())['environment']
    commands = [
        ('preserve_inputs_after', [sys.executable, '-B', str(AUDIT/'preserve_inputs.py'), '--root', str(ROOT), '--frozen-run', cfg['FROZEN_RUN'], '--allg-run', cfg['ALLG_RUN'], '--stage', 'after']),
        ('supplement_pairs', [sys.executable, '-B', str(AUDIT/'supplement_pairs.py')]),
        ('build_report', [sys.executable, '-B', str(AUDIT/'build_step3_report.py'), '--root', str(ROOT)]),
        ('plot_profiles', [sys.executable, '-B', str(AUDIT/'plot_season_profiles.py'), '--root', str(ROOT)]),
    ]
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', PYTHONDONTWRITEBYTECODE='1')
    record = dict(status='running', started_at_utc=now(), new_fitting_or_prediction=False, stages=[])
    logpath = AUDIT/'postprocess.log'
    with logpath.open('x') as log:
        for name, command in commands:
            stage = dict(name=name, command=command, started_at_utc=now())
            print('START', name, flush=True)
            log.write(json.dumps(stage)+'\n');log.flush()
            tick = time.monotonic()
            result = subprocess.run(command, cwd=RESEARCH, env=env, stdout=log, stderr=subprocess.STDOUT)
            stage.update(ended_at_utc=now(), elapsed_seconds=time.monotonic()-tick, returncode=result.returncode)
            record['stages'].append(stage)
            log.write(json.dumps(stage)+'\n');log.flush()
            print('END', name, result.returncode, flush=True)
            if result.returncode:
                record.update(status='failed', ended_at_utc=now())
                break
        else:
            record.update(status='passed', ended_at_utc=now())
    with (AUDIT/'postprocess.json').open('x') as f:
        json.dump(record, f, indent=2);f.write('\n')
    if record['status'] != 'passed':
        raise SystemExit(1)
    out = RESEARCH/'step3_compare'
    shutil.copyfile(logpath, out/'run_records/postprocess_log.txt')
    shutil.copyfile(AUDIT/'postprocess.json', out/'postprocess.json')
    code = out/'execution_code'
    code.mkdir(exist_ok=False)
    names = ['prepare_types.py','preserve_inputs.py','launch_step3.py','watch_step3.py','progress.py',
             'supplement_pairs.py','build_step3_report.py','plot_season_profiles.py',
             'postprocess_step3.py','collect_public.py','check_publication.py','EXECUTION_README_ZH.md']
    for name in names:
        shutil.copyfile(AUDIT/name, code/name)
    with (out/'execution_notes_zh.md').open('a') as f:
        f.write('\n[汇总处理命令与耗时](postprocess.json)；[汇总处理完整日志](run_records/postprocess_log.txt)。\n')
    print('Report-only postprocessing passed; public aggregate files are ready', flush=True)


if __name__ == '__main__':
    main()
