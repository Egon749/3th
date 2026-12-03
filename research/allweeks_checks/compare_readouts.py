"""Prespecified Evidence contrasts, using the patch's company bootstrap and phase definitions."""
import argparse
import sys
from pathlib import Path
import numpy as np
import pandas as pd


def run(root, frozen):
    research = root / 'repo/research'
    sys.path.insert(0, str(research / 'code'))
    from phase_report import load, company_table, phase_months, PHASES, STATES
    runs = [('first', frozen), ('allg', research / 'allweeks_all_global'), ('allleaf', research / 'allweeks_all_leaf')]
    data = load(runs, [2023, 2024, 2025])
    data['phase'] = pd.cut(phase_months(data.landmark), [-1e-9, 3, 6, 9, 12.5], labels=PHASES, right=False).astype(str)
    data = pd.concat([data, data.assign(phase='all')], ignore_index=True)
    companies = company_table(data)
    rows = []
    for (months, phase), subset in companies.groupby(['months', 'phase']):
        for year in [2023, 2024, 2025, 'all']:
            group = subset if year == 'all' else subset[subset.year == year]
            if group.empty:
                continue
            for prefix in ['allg', 'allleaf']:
                target = prefix + ':Evidence_param'
                a = group[group.method == target].set_index(['year', 'code']).sort_index()
                for reference in [prefix + ':Pooled', prefix + ':Fixed', 'V1_Evidence']:
                    b = group[group.method == reference].set_index(['year', 'code']).sort_index()
                    assert a.index.equals(b.index)
                    rng = np.random.default_rng(np.random.SeedSequence([20261202, 0 if year == 'all' else year, int(months), PHASES.index(phase) + 1 if phase in PHASES else 0]))
                    draw = rng.integers(len(a), size=(1000, len(a)))
                    for state in STATES:
                        delta = a['IBS_' + state].to_numpy() - b['IBS_' + state].to_numpy()
                        low, high = np.quantile(delta[draw].mean(1), [.025, .975])
                        rows.append(dict(year=year, months=months, phase=phase, method=target, reference=reference,
                                         state=state, difference=float(delta.mean()), CI_low=float(low), CI_high=float(high),
                                         companies=len(a), bootstrap_reps=1000, bootstrap_seed=20261202))
    pd.DataFrame(rows).to_csv(research / 'phase_compare/evidence_paired_comparators.csv', index=False, float_format='%.17g')
    print('Saved prespecified Evidence comparator contrasts', len(rows))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--frozen-run', type=Path, required=True)
    a = p.parse_args()
    run(a.root, a.frozen_run)
