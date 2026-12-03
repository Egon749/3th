"""Independent checks for the supplied all-weeks patch. No company rows are exported."""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
import numpy as np
import pandas as pd


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8388608), b''):
            h.update(block)
    return h.hexdigest()


def npz(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def run(root):
    research = root / 'repo/research'
    snapshot = json.loads((root / 'audit/input_snapshot.json').read_text())
    frozen = Path(snapshot['frozen_run'])
    sys.path.insert(0, str(research / 'code'))
    from oracle_check import run as oracle
    results = []
    for sampling in ['all_global', 'all_leaf']:
        out = research / ('allweeks_' + sampling)
        assert json.loads((out / 'audit/full_entrypoint.json').read_text())['status'] == 'passed'
        archive = research / 'input/FD_RSF_Parameter_Continuous_Readout_20261202.zip'
        target_archive = out / 'input' / archive.name
        target_archive.parent.mkdir(exist_ok=True)
        if target_archive.exists():
            assert sha(target_archive) == sha(archive)
        else:
            shutil.copyfile(archive, target_archive)
        resume_path = root / 'audit' / ('oracle_completed_' + sampling + '.json')
        if resume_path.exists():
            receipt = json.loads(resume_path.read_text())
            assert receipt['status'] == 'numerical_comparisons_completed'
            for relative, digest in receipt['file_hashes'].items():
                assert sha(out / relative) == digest, relative
            cross = pd.read_csv(out / 'results/original_solver_crosscheck.csv')
            assert cross.year.tolist() == [2023, 2024, 2025]
            assert (cross.max_rate_difference < 1e-9).all() and (cross.max_a_difference < 1e-7).all()
            assert cross.original_solver_sha256.eq(sha(research / 'vendor/original_continuous_readout.py')).all()
            for row in cross.itertuples():
                assert row.intervals == int(np.isfinite(npz(out / f'private/model_{row.year}.npz')['a']).sum())
            audit = dict(status='passed', supplied_archive_sha256=sha(target_archive),
                         intervals=int(cross.intervals.sum()), max_rate_difference=float(cross.max_rate_difference.max()),
                         max_a_difference=float(cross.max_a_difference.max()), unchanged_source=True,
                         recovery='Completed numerical CSV retained after missing archive path stopped metadata writing',
                         numerical_completion_receipt=receipt)
            (out / 'audit/original_solver_crosscheck.json').write_text(json.dumps(audit, indent=2) + '\n')
        else:
            oracle(out)
        for year in [2023, 2024, 2025]:
            model = npz(out / f'private/model_{year}.npz')
            original = npz(frozen / f'private/model_{year}.npz')
            assert float(model['rho']) == float(original['rho'])
            for key in ['tau', 'edges', 'fallback', 'reference']:
                np.testing.assert_array_equal(model[key], original[key])
            routes = npz(out / f'private/routes_{year}.npz')
            original_routes = npz(frozen / f'private/routes_{year}.npz')
            for key in routes:
                np.testing.assert_array_equal(routes[key], original_routes[key])
            training = pd.read_parquet(out / f'private/input_v1/baseline/data/{year}_train_rows.parquet')
            weeks = training.groupby('code').size()
            cohort = pd.read_parquet(out / f'private/cohorts_{year}.parquet')
            info = pd.read_csv(out / f'private/leaves_{year}.csv').set_index('leaf')
            caches = {seed: npz(out / f'private/input_v1/cache/{year}_final_seed{seed}.npz') for seed in [17, 43, 101]}
            offsets = {}; offset = 0
            for seed in [17, 43, 101]:
                offsets[seed] = offset
                offset += len(caches[seed]['locations'])
            max_weight_error = max_exposure_relative = max_event_relative = 0.
            for leaf, frame in cohort.groupby('leaf', sort=True):
                ident = info.loc[leaf]; seed = int(ident.seed); tree = int(ident.tree)
                cache = caches[seed]; local_leaf = leaf - offsets[seed]
                bc = cache['bootstrap_counts'][tree, cache['company_index']]
                expected_rows = np.flatnonzero((cache['train_routes'][:, tree] == local_leaf) & (bc > 0))
                np.testing.assert_array_equal(np.sort(frame.input_index), expected_rows)
                original_rows = training.iloc[frame.input_index.to_numpy()]
                np.testing.assert_array_equal(frame.code.to_numpy(), original_rows.code.to_numpy())
                np.testing.assert_array_equal(frame.annual_time.to_numpy(), original_rows.annual_time.to_numpy())
                np.testing.assert_array_equal(frame.annual_event.to_numpy(), original_rows.annual_event.to_numpy())
                np.testing.assert_array_equal(frame.source.to_numpy(), (original_rows.entry_year.to_numpy() >= year - 3).astype(int))
                denominator = frame.code.map(weeks if sampling == 'all_global' else frame.groupby('code').size()).to_numpy()
                expected_weights = bc[frame.input_index.to_numpy()] / denominator
                max_weight_error = max(max_weight_error, float(np.max(np.abs(frame.w.to_numpy() - expected_weights))))
                expected_scale = frame.code.nunique() / expected_weights.sum()
                np.testing.assert_allclose(model['scale'][leaf], expected_scale, rtol=1e-13)
                left = model['edges'] - 30.
                right = np.minimum(model['edges'], model['tau'][leaf])
                widths = np.maximum(right - left, 0.)
                for source in [0, 1]:
                    mask = frame.source.to_numpy() == source
                    t = frame.annual_time.to_numpy()[mask, None]
                    cause = frame.annual_event.to_numpy()[mask, None]
                    weight = expected_weights[mask, None] * expected_scale
                    E = (weight * np.clip(t - left, 0., widths)).sum(0)
                    in_interval = (t > left) & (t <= right) & (widths > 0)
                    d = np.stack([(weight * in_interval * (cause == k)).sum(0) for k in [1, 2]], axis=-1)
                    max_exposure_relative = max(max_exposure_relative, float(np.max(np.abs(E - model['E'][leaf, :, source]) / np.maximum(1., np.abs(E)))))
                    max_event_relative = max(max_event_relative, float(np.max(np.abs(d - model['d'][leaf, :, source]) / np.maximum(1., np.abs(d)))))
                    np.testing.assert_allclose(E, model['E'][leaf, :, source], rtol=1e-10, atol=1e-10)
                    np.testing.assert_allclose(d, model['d'][leaf, :, source], rtol=1e-10, atol=1e-10)
            assert max_weight_error < 1e-13
            for method in ['B-grid', 'B-native', 'V1_Evidence']:
                a = pd.read_parquet(out / f'private/scores_{year}_{method}.parquet')
                b = pd.read_parquet(frozen / f'private/scores_{year}_{method}.parquet')
                pd.testing.assert_frame_equal(a, b, check_exact=True)
            structural = pd.read_csv(out / 'results/structural_verification.csv')
            structural = structural[structural.year == year]
            results.append(dict(sampling=sampling, year=year, leaves=len(info),
                                leaf_week_memberships=len(cohort), evaluation_rows=len(routes['routes']),
                                max_weight_error=max_weight_error,
                                max_exposure_relative_error=max_exposure_relative,
                                max_event_relative_error=max_event_relative,
                                max_reconstruction_error=float(structural.reconstruction_error.max()),
                                max_probability_sum_error=float(structural.max_sum_error.max()),
                                unchanged_routes_and_support=True, frozen_baseline_scores_identical=True))
            print('Independently verified', sampling, year, flush=True)
    compare = research / 'phase_compare'
    phase = pd.read_csv(compare / 'phase_scores.csv', dtype={'year': str})
    reproduction = []
    for label, out in [('first', frozen), ('allg', research / 'allweeks_all_global'), ('allleaf', research / 'allweeks_all_leaf')]:
        scores = pd.read_csv(out / 'results/all_scores.csv', dtype={'year': str})
        scores = scores[(scores.metric == 'IBS') & scores.window.eq('0_' + scores.months.astype(str))]
        scores = scores[scores.method.isin(['Recent', 'Pooled', 'Fixed', 'Evidence_param'])].copy()
        scores['method'] = label + ':' + scores.method
        joined = phase[phase.phase.eq('all')].merge(scores, on=['year', 'months', 'method', 'state'], validate='one_to_one')
        assert len(joined) == 240
        error = float(np.max(np.abs(joined.company - joined.value)))
        assert error < 1e-12
        reproduction.append(dict(run=label, matched_rows=len(joined), max_IBS_error=error))
    changed = [item['path'] for item in snapshot['files'] if sha(frozen / item['path']) != item['sha256']]
    assert not changed
    receipt = dict(status='passed', source_files_checked=len(snapshot['files']), changed_input_files=changed,
                   baseline_models_retrained=False, rho_refitted=False, company_records_exported=False,
                   source_patch_sha256=snapshot['patch_sha256'], checks=results, phase_reproduction=reproduction)
    (compare / 'independent_validation.json').write_text(json.dumps(receipt, indent=2, allow_nan=False) + '\n')
    print('All independent checks passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    run(parser.parse_args().root)
