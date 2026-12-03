"""Complete three explicitly requested contrasts omitted from the supplied Slurm PAIRS array.

Uses the unchanged phase_report.py and its company draws, after all required experiments pass.
No fitting, prediction generation, new methods, or tuning is performed.
"""
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / 'repo/research'
PAIRS = [
    'sxM:Evidence_param=exR:Recent',
    'sxR:Evidence_param=allg:Pooled',
    'sxR:Evidence_param=exM:Recent',
]


def main():
    for path in [R/'step3_selftest/solver_selftest.json', R/'step3_regression/regression_check.json']:
        assert json.loads(path.read_text())['status'] == 'passed', str(path)
    submission = json.loads((ROOT/'audit/job_submission.json').read_text())
    variants = [j['variant'] for j in submission['jobs'] if j['variant'] != 'compare']
    for v in variants:
        for f in ['verification.json', 'score_summary_checks.json', 'full_entrypoint.json']:
            assert json.loads((R/f'step3_{v}/audit'/f).read_text())['status'] == 'passed'
    runs = [
        'allg=' + submission['environment']['ALLG_RUN'],
        'exM=' + str(R/'step3_exact_mix'),
        'exR=' + str(R/'step3_exact_recovery'),
        'sxM=' + str(R/'step3_shift_exact_mix'),
        'sxR=' + str(R/'step3_shift_exact_recovery'),
    ]
    for scope, years in [('all', []), ('2024on', ['--years', '2024', '2025'])]:
        output = R/'step3_compare'/('supplemental_pairs_' + scope)
        assert not output.exists(), str(output)
        cmd = [sys.executable, '-B', str(R/'code/phase_report.py')]
        for run in runs:
            cmd += ['--run', run]
        for pair in PAIRS:
            cmd += ['--compare', pair]
        cmd += [*years, '--output', str(output)]
        print('COMMAND', json.dumps(cmd), flush=True)
        subprocess.run(cmd, cwd=R, check=True)


if __name__ == '__main__':
    main()
