"""Leaf-local gates for the fixed Keep/Update action experiment."""

from itertools import product

import numpy as np


KEEP, UPDATE, THETA, PHI = range(4)


def parameter_grid():
    """Return the fixed search order, starting with the all-zero gate."""
    zero = {
        "id": "zero",
        "c": 1,
        "temp": 1.0,
        "deadzone": 0.0,
        "disagreement_penalty": 0,
        "disabled": True,
    }
    grid = [zero]
    for c, temp, deadzone, penalty in product(
        (1, 5, 20), (0.5, 1, 2), (0, 0.5, 1), (0, 1, 2)
    ):
        identifier = f"c{c}_t{temp}_d{deadzone}_b{penalty}".replace(".", "p")
        grid.append(
            {
                "id": identifier,
                "c": c,
                "temp": temp,
                "deadzone": deadzone,
                "disagreement_penalty": penalty,
                "disabled": False,
            }
        )
    return grid


def _standard_error(std, n, h):
    se = np.zeros_like(std)
    np.divide(std, np.sqrt(n), out=se, where=n >= 2)
    se[n == 1] = 0.05 * h
    return se


def _signed_evidence(mean, se, disagreement, h, param):
    excess = np.maximum(np.abs(mean) - param["deadzone"] * se, 0)
    scale = param["temp"] * (se + 0.01 * h + param["disagreement_penalty"] * disagreement)
    return np.sign(mean) * np.tanh(excess / scale)


def panel_evidence(mean, std, n, h, param, same):
    """Build the common two-panel evidence, with slots Keep, Update, Theta, Phi.

    The input summaries have shape (leaves, 2). The per-leaf flag 'same'
    marks an identically zero candidate direction. Empty or disabled sources
    are represented only by Phi in the extended mass, even when their
    placeholder beta vector is Theta.
    """
    mean, std, n = (np.asarray(value, dtype=float) for value in (mean, std, n))
    same = np.asarray(same, dtype=bool)
    h = float(h)
    if mean.ndim != 2 or mean.shape[1] != 2 or std.shape != mean.shape or n.shape != mean.shape:
        raise ValueError("mean, std, and n must have the same (leaves, 2) shape")
    if same.shape != (mean.shape[0],):
        raise ValueError("same must contain one flag per leaf")
    if not 0 < h <= 1:
        raise ValueError("h must lie in (0, 1]")
    if not np.all(np.isfinite(n) & (n >= 0) & (n == np.floor(n))):
        raise ValueError("n must contain finite nonnegative integer counts")
    c, temp, deadzone, penalty = (
        param[name] for name in ("c", "temp", "deadzone", "disagreement_penalty")
    )
    if not (np.isfinite([c, temp, deadzone, penalty]).all()
            and c > 0 and temp > 0 and deadzone >= 0 and penalty >= 0):
        raise ValueError("c and temp must be positive and both penalties nonnegative")

    valid = (n > 0) & ~same[:, None]
    if param.get("disabled", False):
        valid[:] = False
    has_sample_variance = valid & (n >= 2)
    if not np.isfinite(mean[valid]).all():
        raise ValueError("each active panel must have a finite mean")
    active_std = std[has_sample_variance]
    if not (np.isfinite(active_std) & (active_std >= 0)).all():
        raise ValueError("active panels with n >= 2 require a finite nonnegative sample std")

    n = np.where(valid, n, 0)
    mean = np.where(valid, mean, 0)
    std = np.where(has_sample_variance, std, 0)
    se = _standard_error(std, n, h)
    disagreement = np.where(valid.all(axis=1), np.abs(mean[:, 0] - mean[:, 1]), 0)

    signed = _signed_evidence(mean, se, disagreement[:, None], h, param)
    beta = np.stack((np.maximum(-signed, 0), np.maximum(signed, 0), 1 - np.abs(signed)), axis=-1)
    r = n / (n + c)
    # Computing the residual from c avoids losing a small Phi when r rounds to 1.
    unreliability = c / (n + c)
    eta = np.where(valid, 0.5 / (0.5 + unreliability), 0)
    phi = np.where(valid, unreliability / (0.5 + unreliability), 1)
    rawstate = np.concatenate((eta[..., None] * beta, phi[..., None]), axis=-1)
    r_star = r[:, 0] + r[:, 1] - r[:, 0] * r[:, 1]
    return {
        "beta": beta,
        "r": r,
        "eta": eta,
        "phi": phi,
        "rawstate": rawstate,
        "valid": valid,
        "n": n,
        "mean": mean,
        "std": std,
        "se": se,
        "signed": signed,
        "disagreement": disagreement,
        "r_star": r_star,
    }


def compute_gates(mean, std, n, h, param, same):
    """Return per-leaf (ER, strict linear, pooled gain) gates and diagnostics."""
    diag = panel_evidence(mean, std, n, h, param, same)
    beta_0, beta_1 = diag["beta"].transpose(1, 0, 2)
    eta_0, eta_1 = diag["eta"].T
    phi_0, phi_1 = diag["phi"].T
    p10 = eta_0 * phi_1
    p01 = phi_0 * eta_1
    p11 = eta_0 * eta_1
    p00 = phi_0 * phi_1
    one_active = p10[:, None] * beta_0 + p01[:, None] * beta_1

    keep_0, update_0, theta_0 = beta_0.T
    keep_1, update_1, theta_1 = beta_1.T
    conditional_conflict = keep_0 * update_1 + update_0 * keep_1
    # On the double-active branch, intersect the two ordinary focal sets.
    # Single-active branches already represent intersections with Phi.
    both_intersection = np.column_stack((
        keep_0 * keep_1 + keep_0 * theta_1 + theta_0 * keep_1,
        update_0 * update_1 + update_0 * theta_1 + theta_0 * update_1,
        theta_0 * theta_1,
    ))
    er_numerator = one_active + p11[:, None] * both_intersection
    er_denominator = p10 + p01 + p11 * (1 - conditional_conflict)
    strict_numerator = one_active + p11[:, None] * (beta_0 + beta_1) / 2
    strict_denominator = p10 + p01 + p11

    # No active evidence leaves the decision wholly uncommitted. A genuine
    # undefined result with active evidence is kept distinct from that case.
    er_defined = er_denominator > 0
    strict_defined = strict_denominator > 0
    er_mass = np.zeros_like(er_numerator)
    er_mass[:, THETA] = 1
    strict_mass = er_mass.copy()
    np.divide(er_numerator, er_denominator[:, None], out=er_mass, where=er_defined[:, None])
    np.divide(
        strict_numerator,
        strict_denominator[:, None],
        out=strict_mass,
        where=strict_defined[:, None],
    )
    er_mass[strict_defined & ~er_defined] = np.nan

    n = diag["n"]
    mean = diag["mean"]
    pooled_n = n.sum(axis=1)
    pooled_mean = np.zeros_like(pooled_n)
    np.divide((n * mean).sum(axis=1), pooled_n, out=pooled_mean, where=pooled_n > 0)
    within_ss = (np.maximum(n - 1, 0) * diag["std"] ** 2).sum(axis=1)
    between_ss = (n * (mean - pooled_mean[:, None]) ** 2).sum(axis=1)
    pooled_variance = np.zeros_like(pooled_n)
    np.divide(
        within_ss + between_ss,
        pooled_n - 1,
        out=pooled_variance,
        where=pooled_n >= 2,
    )
    pooled_std = np.sqrt(pooled_variance)
    pooled_se = _standard_error(pooled_std, pooled_n, h)
    pooled_signed = _signed_evidence(pooled_mean, pooled_se, diag["disagreement"], h, param)

    r_star = diag["r_star"]
    diag.update(
        er_mass=er_mass,
        er_defined=er_defined,
        er_denominator=er_denominator,
        strict_mass=strict_mass,
        strict_denominator=strict_denominator,
        conditional_conflict=conditional_conflict,
        conflict=p11 * conditional_conflict,
        phi_joint=p00,
        pooled_n=pooled_n,
        pooled_mean=pooled_mean,
        pooled_std=pooled_std,
        pooled_se=pooled_se,
        pooled_signed=pooled_signed,
    )
    return r_star * er_mass[:, UPDATE], r_star * strict_mass[:, UPDATE], (
        r_star * np.maximum(pooled_signed, 0)
    ), diag
