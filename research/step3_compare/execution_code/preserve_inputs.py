"""Read-only hashes of the frozen runs and protected published products."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8388608), b''):
            h.update(block)
    return h.hexdigest()


def save(path, data):
    with path.open('x') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--frozen-run', type=Path, required=True)
    p.add_argument('--allg-run', type=Path, required=True)
    p.add_argument('--stage', choices=['before', 'after'], required=True)
    a = p.parse_args()
    research = a.root / 'repo/research'
    audit = a.root / 'audit'
    source = json.loads((research / 'audit/input_manifest.json').read_text())
    prior = json.loads((research / 'phase_compare/input_snapshot.json').read_text())
    assert len(source) == 45 and len(prior['files']) == 67
    expected = {r['path']: r['sha256'] for r in prior['files']}
    for r in source:
        assert expected['private/input_v1/' + r['path']] == r['sha256']
    actual = [dict(path=name, bytes=(a.frozen_run / name).stat().st_size,
                   sha256=sha(a.frozen_run / name)) for name in sorted(expected)]
    changed = [r['path'] for r in actual if r['sha256'] != expected[r['path']]]
    now = datetime.now(timezone.utc).isoformat()
    receipt = dict(stage=a.stage, timestamp_utc=now, frozen_run=str(a.frozen_run),
                   status='failed' if changed else 'passed', files=actual, changed=changed,
                   reference_v1_manifest='research/audit/input_manifest.json (45 files)',
                   reference_67_snapshot='research/phase_compare/input_snapshot.json (45 V1 files + 21 private score files + protocol)',
                   v1_manifest_count=45, frozen_snapshot_count=67)
    save(audit / ('frozen_inputs_' + a.stage + '.json'), receipt)
    assert not changed, ('Frozen input hash mismatch', changed)
    roots = {'FROZEN_RUN': a.frozen_run, 'ALLG_RUN': a.allg_run,
             'models': a.root / 'repo/models',
             'allweeks_results': research / 'allweeks_results',
             'phase_compare': research / 'phase_compare',
             'step2_results': research / 'step2_results',
             'step2_compare': research / 'step2_compare',
             **{name: research / name for name in ['step2_leaf', 'step2_shift', 'step2_season']},
             'type_sources': a.root / 'private/type_sources'}
    entries = []
    for label, folder in roots.items():
        assert folder.is_dir(), folder
        for f in sorted(folder.rglob('*')):
            if f.is_file():
                entries.append(dict(group=label, path=str(f.relative_to(folder)),
                                    bytes=f.stat().st_size, sha256=sha(f)))
    record = dict(stage=a.stage, timestamp_utc=now, roots={k:str(v) for k,v in roots.items()},
                  file_count=len(entries), files=entries)
    save(audit / ('protected_products_' + a.stage + '.json'), record)
    if a.stage == 'after':
        before = json.loads((audit / 'protected_products_before.json').read_text())
        key = lambda r: (r['group'], r['path'])
        old = {key(r): (r['bytes'],r['sha256']) for r in before['files']}
        new = {key(r): (r['bytes'],r['sha256']) for r in entries}
        differences = [dict(group=k[0], path=k[1]) for k in sorted(old.keys() | new.keys()) if old.get(k) != new.get(k)]
        env = json.loads((audit/'job_submission.json').read_text())['environment']
        type_check = dict(status='not_used')
        type_changed = False
        if env.get('DELISTING_TYPES'):
            expected_type = json.loads((audit/'delisting_type_source.json').read_text())['output_sha256']
            actual_type = sha(Path(env['DELISTING_TYPES']))
            type_changed = actual_type != expected_type
            type_check = dict(status='failed' if type_changed else 'passed', expected_sha256=expected_type, actual_sha256=actual_type)
        result = dict(status='failed' if differences or type_changed else 'passed', source_files=67,
                      protected_files=len(entries), changed_files=differences,
                      no_forest_training=True, no_rho_search=True, generated_type_input=type_check)
        save(audit / 'input_preservation.json', result)
        assert not differences, ('Protected products changed', differences)
        assert not type_changed, ('Generated delisting type input changed', type_check)
    print(a.stage, 'passed:', len(actual), 'frozen input hashes;', len(entries), 'protected files', flush=True)


if __name__ == '__main__':
    main()
