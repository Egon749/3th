"""Verify the exact staged public scope; never read private company records."""
import argparse
import ast
import csv
import hashlib
import json
from pathlib import Path
import subprocess

BASE = '0b80ecd58fbd6972fec91c27518b2e15fdc44388'
PATCH_HASH = '2cc2099800e2311a2a05b4700ae94f61689cb4214697ddb9fa199ad9bb45904a'
RULES_HASH = '63986c37a3b0b94d57fcbe3ce146ac34eeea0c59b6e46989ea99282d7f766a33'
OUT = Path('research/step2_compare')
RECORDS = {str(OUT / n) for n in ['public_delivery_manifest.json', 'publication_scope_check.json']}


def git(*args):
    return subprocess.check_output(['git', *args])


def check(write=False):
    patch = Path('research/patches/fdrsf_step2.patch')
    assert hashlib.sha256(patch.read_bytes()).hexdigest() == PATCH_HASH
    assert hashlib.sha256(Path('research/README_ZH.md').read_bytes()).hexdigest() == RULES_HASH
    assert git('rev-parse', 'HEAD').decode().strip() == BASE
    # Preserve supplied patch/report bytes. Record formatting separately from
    # the user-required scientific assertions and publication privacy checks.
    whitespace = subprocess.run(['git', 'diff', '--cached', '--check'], capture_output=True, text=True)
    git('diff', '--cached', '--exit-code', '--', 'models', 'research/allweeks_results', 'research/phase_compare')
    git('apply', '--reverse', '--check', str(patch))
    source = {line[6:] for line in patch.read_text().splitlines() if line.startswith('+++ b/')}
    names = set(git('diff', '--cached', '--name-only', '-z').decode().split('\0')) - {''}
    assert source <= names
    files = []
    csv_headers = {}
    forbidden_columns = {'company_id', 'firm_id', 'stock_code', 'ticker', 'landmark_date', 'row_id', 'input_index'}
    for name in sorted(names):
        p = Path(name)
        assert 'private' not in p.parts, name
        assert not p.name.startswith(('predictions_', 'scores_', 'cohorts_')), name
        assert p.suffix not in {'.npz', '.parquet', '.pkl', '.pickle', '.joblib'}, name
        if name.startswith('research/step2_regression/'):
            assert name == 'research/step2_regression/regression_check.json'
        allowed = name in source or name == str(patch) or name in {
            'research/step2_selftest/solver_selftest.json',
            'research/step2_regression/regression_check.json',
        } or name.startswith(('research/step2_results/', 'research/step2_compare/'))
        assert allowed, name
        data = git('show', ':' + name)
        assert data == p.read_bytes(), 'Unstaged content differs: ' + name
        if p.suffix == '.py':
            ast.parse(data, filename=name)
        if p.suffix == '.csv':
            header = next(csv.reader(data.decode().splitlines()))
            assert not forbidden_columns.intersection(header), name
            csv_headers[name] = header
        if name not in RECORDS:
            files.append(dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
    if write:
        assert not names.intersection(RECORDS)
        checks = dict(status='passed', base_commit=BASE, patch_sha256=PATCH_HASH,
                      staged_payload_files=len(files), final_public_files=len(names | RECORDS),
                      protected_repository_paths_unchanged=True, original_patch_reverse_check='passed',
                      forbidden_payloads_found=[], regression_public_files=['regression_check.json'],
                      company_week_columns='aggregate scoring values, not company identifiers',
                      additional_whitespace_check=dict(exit_code=whitespace.returncode,
                          status='passed' if whitespace.returncode == 0 else 'formatting_findings_preserved',
                          record='run_records/publication_whitespace_check.txt'),
                      csv_headers=csv_headers)
        manifest = dict(status='passed', excluded_self_records=sorted(RECORDS), files=files)
        for name, value in [('publication_scope_check.json', checks), ('public_delivery_manifest.json', manifest)]:
            with (OUT / name).open('x') as f:
                json.dump(value, f, ensure_ascii=False, indent=2)
                f.write('\n')
    else:
        manifest = json.loads((OUT / 'public_delivery_manifest.json').read_text())
        assert manifest['files'] == files
        assert RECORDS <= names
        assert json.loads((OUT / 'publication_scope_check.json').read_text())['final_public_files'] == len(names)
    print(json.dumps(dict(status='passed', staged_files=len(names), payload_files=len(files), private_files=0)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    check(parser.parse_args().write)
