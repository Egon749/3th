"""Continuous maximum-plausibility readout for rho_recent=1.

Only public sufficient statistics and saved rates are used. No forest is loaded.
The one-dimensional variational problem is solved by enumerating all numerical
stationary candidates using the at-most-quartic numerator of its second
derivative. Endpoints and turning points are included. This is floating-point
numerical verification, not a formal interval-arithmetic certificate.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.polynomial import Polynomial as Poly
from scipy.optimize import brentq
from scipy.special import xlogy


def log_relative(theta, counts, exposure):
    if exposure == 0:
        return 0.0
    total = 0.0
    for lam, d in zip(theta, counts):
        if d:
            if lam <= 0:
                return -math.inf
            mean = d / exposure
            total += d * math.log(lam / mean) - exposure * (lam - mean)
        else:
            total -= exposure * lam
    return float(total)


def kl_binary(a, r):
    return float(xlogy(a, a / r) + xlogy(1 - a, (1 - a) / (1 - r)))


def continuous_readout(Eo, do, En, dn, r=0.9):
    do, dn = np.asarray(do, float), np.asarray(dn, float)
    if Eo + En == 0:
        return dict(theta=np.full(2, np.nan), a=math.nan, identified=False)
    if r == 0:
        return dict(theta=dn / En if En else np.full(2, np.nan), a=0.0,
                    identified=bool(En))
    if r == 1:
        return dict(theta=(do + dn) / (Eo + En), a=1.0, identified=True)

    def theta(a):
        return (dn + a * do) / (En + a * Eo)

    def objective(th):
        lo = log_relative(th, do, Eo)
        return log_relative(th, dn, En) + float(np.logaddexp(math.log1p(-r), math.log(r) + lo))

    if En == 0 or Eo == 0 or np.sum(do + dn) == 0:
        th = do / Eo if En == 0 else dn / En
        return dict(theta=th, a=r, identified=True, candidate_count=1,
                    turning_count=0, objective=objective(th), consistency_error=0.0,
                    variational_gap=0.0, grid_objective_gain=0.0)

    def profile(a):
        th = theta(a)
        lo = log_relative(th, do, Eo)
        return log_relative(th, dn, En) + (0.0 if a == 0 else a * lo) - kl_binary(a, r)

    def first(a):
        return log_relative(theta(a), do, Eo) - math.log(a * (1 - r) / (r * (1 - a)))

    # H'' has a polynomial numerator after clearing strictly positive
    # denominators on (0,r). Exposure scaling reduces coefficient magnitudes.
    scale = max(Eo, En)
    eo, en = Eo / scale, En / scale
    ep = Poly([en, eo])
    active = np.flatnonzero(do + dn > 0)
    cp = [Poly([dn[k], do[k]]) for k in active]
    prod = Poly([1.0])
    for c in cp:
        prod *= c
    numerator = -(ep * ep * prod)
    for i, k in enumerate(active):
        other = Poly([1.0])
        for j, c in enumerate(cp):
            if i != j:
                other *= c
        numerator += (do[k] * en - dn[k] * eo) ** 2 * Poly([0.0, 1.0, -1.0]) * other
    coef = numerator.coef / np.max(np.abs(numerator.coef))
    poly = Poly(coef)
    turning = sorted(float(z.real) for z in poly.roots()
                     if abs(z.imag) < 1e-7 and 1e-13 < z.real < r - 1e-13)
    turning = [z for j, z in enumerate(turning)
               if j == 0 or abs(z - turning[j - 1]) > 1e-10]
    epsilon = 1e-14
    partitions = [epsilon, *turning, r]
    candidates = [0.0, r, *turning]
    for left, right in zip(partitions[:-1], partitions[1:]):
        fl, fr = first(left), first(right)
        if abs(fl) < 1e-10:
            candidates.append(left)
        if abs(fr) < 1e-10:
            candidates.append(right)
        if fl * fr < 0:
            candidates.append(brentq(first, left, right, xtol=1e-15, rtol=1e-13))
    best = max(candidates, key=profile)
    th = theta(best)
    lo = log_relative(th, do, Eo)
    effective = 0.0 if lo == -math.inf else math.exp(math.log(r) + lo - np.logaddexp(math.log1p(-r), math.log(r) + lo))
    gap = objective(th) - profile(best)
    # Independent deterministic scan checks the continuous profile values.
    scan = np.unique(np.r_[0.0, np.geomspace(1e-12, r, 151), np.linspace(0.0, r, 301)])
    scan_max = max(profile(a) for a in scan)
    assert profile(best) >= scan_max - 1e-9
    assert abs(effective - best) < 1e-8
    assert abs(gap) < 1e-9
    return dict(theta=th, a=best, identified=True, candidate_count=len(candidates),
                turning_count=len(turning), objective=objective(th),
                consistency_error=abs(effective - best), variational_gap=gap)


def curve(rates, edges, support, times):
    out = []
    for t in times:
        if t > support + 1e-9:
            out.append([np.nan] * 3)
            continue
        S, D, R = 1.0, 0.0, 0.0
        for h, b in enumerate(edges):
            a = 0.0 if h == 0 else edges[h - 1]
            dt = max(0.0, min(t, b, support) - a)
            if dt == 0:
                break
            ld, lr = rates[h]
            total = ld + lr
            if not np.isfinite(total):
                raise ValueError('Unsupported rate inside the supported curve')
            event = -math.expm1(-total * dt)
            if total:
                D += S * ld / total * event
                R += S * lr / total * event
            S *= math.exp(-total * dt)
        out.append([S, D, R])
    ans = np.asarray(out)
    ok = np.isfinite(ans).all(1)
    assert np.min(ans[ok]) >= -1e-12
    assert np.max(abs(ans[ok].sum(1) - 1)) < 1e-12
    assert np.min(np.diff(ans[ok, 1:], axis=0), initial=0) > -1e-12
    return ans


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', type=Path, required=True, help='Public pilot package root')
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    st = pd.read_csv(args.input / 'results/interval_sufficient_statistics.csv')
    saved = pd.read_csv(args.input / 'results/parameters.csv')
    support = pd.read_csv(args.input / 'results/curve_support.csv')
    rows, summaries, curves = [], [], []
    for case in ['L', 'H']:
        ff = st[st['case'] == case]
        old = ff[ff.source == 'old'].sort_values('atom').reset_index(drop=True)
        recent = ff[ff.source == 'recent'].sort_values('atom').reset_index(drop=True)
        edges = old.right_days.to_numpy(float)
        rates = np.full((len(edges), 2), np.nan)
        for h, (o, n) in enumerate(zip(old.itertuples(), recent.itertuples())):
            do, dn = np.array([o.dD, o.dR], float), np.array([n.dD, n.dR], float)
            result = continuous_readout(o.E, do, n.E, dn)
            rec = dict(case=case, atom=o.atom, left_days=o.left_days, right_days=o.right_days,
                       old_E=o.E, old_dD=o.dD, old_dR=o.dR,
                       recent_E=n.E, recent_dD=n.dD, recent_dR=n.dR,
                       rho_old=0.9, effective_old=result['a'], identified=result['identified'])
            if result['identified']:
                rates[h] = result['theta']
                s = saved[(saved['case'] == case) & (saved.atom == o.atom) &
                          (saved.method == 'Frozen-rho') & (saved.resolution == 'primary')].iloc[0]
                old_theta = np.array([s.lambda_D, s.lambda_R])
                old_objective = log_relative(old_theta, dn, n.E) + np.logaddexp(
                    math.log(0.1), math.log(0.9) + log_relative(old_theta, do, o.E))
                gain = result['objective'] - old_objective
                assert gain >= -1e-9
                rec.update(lambda_D=rates[h, 0], lambda_R=rates[h, 1],
                           grid_lambda_D=s.lambda_D, grid_lambda_R=s.lambda_R,
                           objective_gain=gain,
                           rate_changed=bool(np.max(abs(rates[h] - old_theta)) > 1e-10),
                           **{k: result[k] for k in ['candidate_count', 'turning_count', 'consistency_error', 'variational_gap']})
            rows.append(rec)
        end = float(support[(support['case'] == case) & (support.method == 'Frozen-rho') &
                            (support.resolution == 'primary')].iloc[0].support_end_days)
        times = np.unique(np.r_[0.0, edges[edges <= end], end])
        fresh = curve(rates, edges, end, times)
        reference = {}
        for method in ['Frozen-rho', 'Pooled']:
            sg = saved[(saved['case'] == case) & (saved.method == method) &
                       (saved.resolution == 'primary')].sort_values('atom')
            reference[method] = curve(sg[['lambda_D', 'lambda_R']].to_numpy(float), edges, end, times)
        for i, t in enumerate(times):
            for name, arr in [('Frozen-continuous', fresh), *reference.items()]:
                curves.append(dict(case=case, method=name, time_days=t,
                                   S=arr[i, 0], F_D=arr[i, 1], F_R=arr[i, 2]))
        summaries.append(dict(case=case, support_end=end,
            max_D_change_vs_grid_at_report_times=float(np.max(abs(fresh[:, 1] - reference['Frozen-rho'][:, 1]))),
            max_R_change_vs_grid_at_report_times=float(np.max(abs(fresh[:, 2] - reference['Frozen-rho'][:, 2]))),
            continuous_minus_pooled_max_D_at_report_times=float(np.max(fresh[:, 1] - reference['Pooled'][:, 1])),
            continuous_minus_pooled_min_D_at_report_times=float(np.min(fresh[:, 1] - reference['Pooled'][:, 1])),
            max_R_difference_vs_pooled_at_report_times=float(np.max(abs(fresh[:, 2] - reference['Pooled'][:, 2])))))
    frame = pd.DataFrame(rows)
    frame.to_csv(args.output / 'continuous_parameters.csv', index=False)
    pd.DataFrame(curves).to_csv(args.output / 'continuous_leaf_curves.csv', index=False)
    pd.DataFrame(summaries).to_csv(args.output / 'curve_comparison.csv', index=False)
    identified = frame[frame.identified]
    summary = dict(
        identified_leaf_intervals=len(identified),
        changed_intervals=int(identified.rate_changed.sum()),
        max_self_consistency_error=float(identified.consistency_error.max()),
        max_abs_variational_gap=float(identified.variational_gap.abs().max()),
        min_objective_gain=float(identified.objective_gain.min()),
        curve_comparison=summaries,
        scope='Same public statistics, rho=(0.9,1), no source records, forest loading, rho fitting, evaluation labels or K estimation.',
        numerical_scope='Quartic turning points, all bracketed stationary points and endpoints; independent deterministic scan. Floating-point numerical verification, not interval-arithmetic certification.')
    (args.output / 'verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
