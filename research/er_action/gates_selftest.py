"""Exercise the Keep/Update gate operators on synthetic inputs."""

import argparse
import json
from pathlib import Path

import numpy as np

try:
    from .gates import PHI, THETA, UPDATE, compute_gates, parameter_grid
except ImportError:
    from gates import PHI, THETA, UPDATE, compute_gates, parameter_grid


H = 0.25
ATOL = 2e-14
PARAM = {
    "id": "synthetic",
    "c": 1,
    "temp": 1,
    "deadzone": 0,
    "disagreement_penalty": 0,
    "disabled": False,
}
FOCAL_SETS = (
    frozenset({"Keep"}),
    frozenset({"Update"}),
    frozenset({"Keep", "Update"}),
    frozenset({"Keep", "Update", "outside"}),
)


def _enumerate_er(left, right):
    products = {}
    for a, mass_a in zip(FOCAL_SETS, left, strict=True):
        for b, mass_b in zip(FOCAL_SETS, right, strict=True):
            intersection = a & b
            products[intersection] = products.get(intersection, 0) + mass_a * mass_b
    mass = np.array([products.get(a, 0) for a in FOCAL_SETS[:3]])
    return mass / mass.sum(), products[frozenset()], products[FOCAL_SETS[PHI]]


def _check_enumeration():
    rng = np.random.default_rng(51102)
    shape = (64, 2)
    means = rng.normal(0, 0.012, shape)
    stds = rng.uniform(0.001, 0.022, shape)
    counts = rng.integers(0, 16, size=shape)
    counts[~counts.any(axis=1), 0] = 1
    same = np.zeros(shape[0], dtype=bool)
    max_delta = 0.0
    for param in parameter_grid()[1:]:
        er, strict, pooled, diag = compute_gates(means, stds, counts, H, param, same)
        for index, (left, right) in enumerate(diag["rawstate"]):
            mass, conflict, phi_joint = _enumerate_er(left, right)
            max_delta = max(max_delta, np.max(np.abs(diag["er_mass"][index] - mass)))
            np.testing.assert_allclose(diag["er_mass"][index], mass, atol=ATOL, rtol=0)
            np.testing.assert_allclose(diag["conflict"][index], conflict, atol=ATOL, rtol=0)
            np.testing.assert_allclose(diag["phi_joint"][index], phi_joint, atol=ATOL, rtol=0)
        for gate in (er, strict, pooled):
            assert np.all((gate >= 0) & (gate <= diag["r_star"] + ATOL))
        swapped = compute_gates(means[:, ::-1], stds[:, ::-1], counts[:, ::-1], H, param, same)
        np.testing.assert_allclose(swapped[:3], (er, strict, pooled), atol=ATOL, rtol=0)

    return {"leaves": shape[0], "positive_parameter_points": 81, "max_mass_delta": max_delta}


def _check_missing_neutral_and_single():
    means = np.array([[0.02, np.nan], [0.02, 0.0], [np.nan, np.nan], [0.01, np.nan]])
    stds = np.array([[0.02, np.nan], [0.02, 0.0], [np.nan, np.nan], [np.nan, np.nan]])
    counts = np.array([[5, 0], [5, 5], [0, 0], [1, 0]])
    er, strict, pooled, diag = compute_gates(means, stds, counts, H, PARAM, [False] * len(means))
    np.testing.assert_array_equal(diag["rawstate"][0, 1], [0, 0, 0, 1])
    assert diag["rawstate"][1, 1, THETA] > 0
    assert diag["rawstate"][1, 1, PHI] < 1
    for index in (0, 3):
        expected = diag["r"][index, 0] * diag["beta"][index, 0, UPDATE]
        np.testing.assert_allclose([er[index], strict[index], pooled[index]], expected, atol=ATOL)
    assert diag["se"][3, 0] == 0.05 * H
    assert diag["pooled_se"][3] == 0.05 * H
    assert abs(er[0] - er[1]) > 1e-4
    np.testing.assert_array_equal([er[2], strict[2], pooled[2]], [0, 0, 0])
    assert not diag["er_defined"][2]
    np.testing.assert_array_equal(diag["er_mass"][2], [0, 0, 1])
    return {"missing_gate": er[0], "scored_neutral_gate": er[1], "singleton_gate": er[3]}


def _check_support_limit_and_same():
    means = np.array([[0.03, 0.02], [0.0, 0.0]])
    stds = np.full_like(means, 0.004)
    counts = np.array([[6, 5], [6, 5]])
    er, strict, pooled, diag = compute_gates(
        means, stds, counts, H, dict(PARAM, c=1e15), [False, False]
    )
    assert 0 < er[0] < 2e-14
    assert 0 < strict[0] < 2e-14
    assert 0 < pooled[0] < 2e-14
    np.testing.assert_array_equal(diag["er_mass"][1], [0, 0, 1])
    disabled_cases = (
        compute_gates(means, stds, counts, H, PARAM, [True, True]),
        compute_gates(means, stds, counts, H, parameter_grid()[0], [False, False]),
    )
    for disabled in disabled_cases:
        np.testing.assert_array_equal(disabled[:3], np.zeros((3, 2)))
        np.testing.assert_array_equal(disabled[3]["eta"], np.zeros((2, 2)))
        np.testing.assert_array_equal(disabled[3]["phi"], np.ones((2, 2)))
    return {"max_gate_with_c_1e15": max(er.max(), strict.max(), pooled.max())}


def _check_conflict():
    half_commitment = 0.01 * H * np.arctanh(0.5)
    means = np.array([[half_commitment, -half_commitment], [0.2, -0.2]])
    stds = np.zeros_like(means)
    counts = np.full(means.shape, 5)
    er, strict, pooled, diag = compute_gates(means, stds, counts, H, PARAM, [False, False])
    np.testing.assert_allclose(diag["eta"], 0.75, atol=ATOL, rtol=0)
    np.testing.assert_allclose(diag["er_mass"][:, UPDATE], [5 / 17, 0.5], atol=ATOL, rtol=0)
    np.testing.assert_allclose(diag["strict_mass"][:, UPDATE], [0.25, 0.5], atol=ATOL, rtol=0)
    np.testing.assert_allclose(diag["conditional_conflict"], [0.25, 1], atol=ATOL, rtol=0)
    np.testing.assert_allclose(diag["conflict"], [0.140625, 0.5625], atol=ATOL, rtol=0)
    assert er[0] > strict[0] > pooled[0]
    assert np.all(diag["er_denominator"] > 0)
    np.testing.assert_allclose(diag["strict_mass"].sum(axis=1), 1, atol=ATOL, rtol=0)
    return {"er_update_mass": diag["er_mass"][0, UPDATE], "strict_update_mass": 0.25}


def _check_pooled():
    panel_samples = (np.array([0.1, 0.2, 0.35]), np.array([-0.1, 0.12]))
    means = [[sample.mean() for sample in panel_samples]]
    stds = [[sample.std(ddof=1) for sample in panel_samples]]
    counts = [[len(sample) for sample in panel_samples]]
    param = dict(PARAM, temp=2, deadzone=0.5, disagreement_penalty=1)
    _, _, pooled, diag = compute_gates(means, stds, counts, H, param, [False])
    combined = np.concatenate(panel_samples)
    std = combined.std(ddof=1)
    se = std / np.sqrt(len(combined))
    np.testing.assert_allclose(diag["pooled_mean"], combined.mean(), atol=ATOL, rtol=0)
    np.testing.assert_allclose(diag["pooled_std"], std, atol=ATOL, rtol=0)
    np.testing.assert_allclose(diag["pooled_se"], se, atol=ATOL, rtol=0)
    expected = np.tanh(
        max(combined.mean() - 0.5 * se, 0) / (2 * (se + 0.01 * H + abs(means[0][0] - means[0][1])))
    )
    np.testing.assert_allclose(pooled, expected * diag["r_star"], atol=ATOL, rtol=0)
    return {"pooled_mean": combined.mean(), "pooled_std": std}


def _check_probability_mixing():
    baseline = np.array([[0.20, 0.25, 0.55], [0.20, 0.35, 0.45]])
    target = np.array([[0.20, 0.75, 0.05], [0.20, 0.65, 0.15]])
    truth = np.array([1.0, 0.0, 0.0])
    mixed = baseline + H * (target - baseline)
    np.testing.assert_array_equal(mixed[:, 0], baseline[:, 0])
    baseline_loss = np.square(baseline.mean(axis=0) - truth).sum()
    target_loss = np.square(target.mean(axis=0) - truth).sum()
    mixed_loss = np.square(mixed.mean(axis=0) - truth).sum()
    assert mixed_loss < baseline_loss < target_loss
    mean_of_leaf_mixed_loss = np.square(mixed - truth).sum(axis=1).mean()
    assert abs(mean_of_leaf_mixed_loss - mixed_loss) > 1e-4
    np.testing.assert_allclose([baseline_loss, target_loss, mixed_loss], [0.98, 1.14, 0.96], atol=ATOL)
    return {
        "forest_baseline": baseline_loss,
        "forest_target": target_loss,
        "forest_fixed_step": mixed_loss,
        "mean_leaf_fixed_step": mean_of_leaf_mixed_loss,
    }


def run():
    grid = parameter_grid()
    assert len(grid) == 82 and len({param["id"] for param in grid}) == 82
    assert [param["id"] for param in grid if param["disabled"]] == ["zero"]
    return {
        "status": "passed",
        "parameter_options": len(grid),
        "focal_intersection": _check_enumeration(),
        "missing_and_single": _check_missing_neutral_and_single(),
        "limit_and_disabled": _check_support_limit_and_same(),
        "opposite_panels": _check_conflict(),
        "pooled_variance": _check_pooled(),
        "fixed_step_and_forest_aggregation": _check_probability_mixing(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, help="optional destination for the test result")
    args = parser.parse_args()
    output = json.dumps(run(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.json:
        args.json.write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
