"""Exact complete-curve quadratic readout and independent bounded-risk guard."""
import numpy as np
import pandas as pd
from frozen_scoring import primitive, losses


def score_curves(P, edges, horizon, time, event):
    return losses(primitive(P[:, :, 1:], edges), horizon, time, event)


def coefficients(P0, P1, edges, horizon, time, event):
    l0 = score_curves(P0, edges, horizon, time, event)[0]
    l1 = score_curves(P1, edges, horizon, time, event)[0]
    lm = score_curves((P0+P1)/2, edges, horizon, time, event)[0]
    A = 2*(l0+l1-2*lm)
    assert A.min() > -1e-10
    A = np.maximum(A, 0.)  # cancellation only; materially negative A is an error
    B = (l1-l0-A)/2
    return l0, A, B


def company_coefficients(P0, P1, edges, horizon, time, event, codes):
    l0, A, B = coefficients(P0, P1, edges, horizon, time, event)
    data = pd.DataFrame(dict(code=codes, L0=l0[:, 3], A=A[:, 3], B=B[:, 3],
                             horizon=horizon))
    out = data.groupby('code', sort=True).mean()
    out['weeks'] = data.groupby('code').size()
    return out


def optimum(A, B):
    assert np.isfinite([A, B]).all() and A >= 0
    return float(np.clip(-B/A, 0, 1)) if A > 0 else 0.


def certify(company_delta, gamma, alpha):
    z = np.asarray(company_delta, float)/2
    assert len(z) > 0 and np.isfinite(z).all() and z.min() >= -1-1e-12 and z.max() <= 1+1e-12
    assert 0 <= gamma <= 1 and 0 < alpha < 1
    if gamma == 0:
        assert np.max(abs(z)) < 1e-12
        return dict(gamma_deployed=0., reason='exact_baseline_identity',
                    mean_difference_normalized=0., upper_bound_normalized=0.,
                    radius_normalized=0., n_companies=len(z), accepted=True)
    radius = float(np.sqrt(2*np.log(1/alpha)/len(z)))
    upper = float(z.mean()+radius)
    accepted = upper <= 0
    return dict(gamma_deployed=gamma if accepted else 0.,
                reason='certified_noninferior' if accepted else 'insufficient_independent_evidence',
                mean_difference_normalized=float(z.mean()), upper_bound_normalized=upper,
                radius_normalized=radius, n_companies=len(z), accepted=bool(accepted))
