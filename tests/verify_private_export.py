"""Compare the export against a completed private run; write aggregate checks only."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from inference import METHODS, SEEDS, predict, route_member
from core import leaf_predict, loadnp, routing_matrix, sha


def verify(original):
    allowed = {'rates', 'tau', 'fallback', 'edges', 'reference', 'features',
               'low', 'high', 'missing', 'tree', 'node', 'member_weight', 'tree_weight'}
    manifest = json.loads((ROOT / 'models/manifest.json').read_text())
    for entry in manifest['model_files']:
        path = ROOT / entry['path']
        assert sha(path) == entry['sha256'] == sha(original / 'private' / path.name)
        member = loadnp(path)
        assert set(member) == allowed
        assert all(value.dtype.kind in 'biuf' for value in member.values())
        assert np.max((member['features'] >= 0).sum(1)) <= 2

    checks = []
    input_hashes = {}
    for year in (2023, 2024, 2025):
        paths = [original / 'private/input_v1/baseline/data' / f'{year}_test.npz',
                 original / 'private' / f'routes_{year}.npz',
                 original / 'private' / f'model_{year}.npz']
        input_hashes.update({path: sha(path) for path in paths})
        # Load features and frozen routes only; evaluation outcomes are not used.
        with np.load(paths[0], allow_pickle=False) as source:
            X = source['X_B']
        with np.load(paths[1], allow_pickle=False) as source:
            original_routes = source['routes']
        model = loadnp(paths[2])
        times = np.unique(np.r_[0., 15.5, 180., 365., 540., 548., 731.,
                                model['edges'], model['edges'] - 1e-7,
                                model['tau'], model['tau'] + 1e-7,
                                model['edges'][-1] + 30.])
        W = routing_matrix(original_routes, len(model['tau']))
        for method in METHODS:
            offset = 0
            for member_index, seed in enumerate(SEEDS):
                member = loadnp(ROOT / 'models' / f'member_{year}_{seed}_{method}.npz')
                routed = route_member(X, member)
                expected_route = original_routes[:, member_index * 32:(member_index + 1) * 32] - offset
                np.testing.assert_array_equal(routed, expected_route)
                offset += len(member['tau'])
            assert offset == len(model['tau'])
            actual = predict(X, year, method, times)
            leaf = leaf_predict(model, method, times)
            expected = (W @ leaf.reshape(len(leaf), -1)).reshape(actual.shape)
            error = float(np.max(np.abs(actual - expected)))
            mass_error = float(np.max(np.abs(actual.sum(-1) - 1)))
            minimum = float(actual.min())
            minimum_increment = float(np.diff(actual[:, :, 1:], axis=1).min())
            assert error < 1e-12 and mass_error < 1e-12
            assert minimum >= -1e-12 and minimum_increment >= -1e-12
            checks.append(dict(year=year, method=method, rows=len(X), times=len(times),
                               routes_exact=True, max_prediction_error=error,
                               max_probability_sum_error=mass_error,
                               min_probability=minimum,
                               min_CIF_increment=minimum_increment))
    assert all(sha(path) == digest for path, digest in input_hashes.items())
    return dict(status='passed', model_files=len(manifest['model_files']),
                evaluation_rows=sum(row['rows'] for row in checks if row['method'] == METHODS[0]),
                method_year_combinations=len(checks), evaluation_outcomes_used=False,
                private_inputs_unchanged=True, all_export_hashes_match_original=True,
                prediction_tolerance=1e-12,
                time_checks='All 30-day boundaries, just before each boundary, all leaf support endpoints, just after each endpoint, additional continuous times and beyond final grid',
                checks=checks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-run', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.original_run)
    with args.output.open('x') as out:
        json.dump(result, out, ensure_ascii=False, indent=2, allow_nan=False)
        out.write('\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'checks'}))
