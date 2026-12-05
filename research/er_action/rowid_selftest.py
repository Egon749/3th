"""Exercise the outer row-identity checks with synthetic archives."""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from evaluate import _canonical_row_ids, _match_row_ids, _prediction_regression, _route_regression


def _must_reject(fn, message):
    try:
        fn()
    except ValueError as error:
        assert message in str(error), str(error)
    else:
        raise AssertionError("An invalid synthetic row archive was accepted.")


def run():
    numbers = np.array([12, 0, np.iinfo(np.int64).max], dtype=np.int64)
    text = ["12", "0", "9223372036854775807"]
    canonical = _canonical_row_ids(numbers, "Synthetic integer IDs")
    np.testing.assert_array_equal(canonical, text)
    for source in (np.array(text), np.array(text, dtype=object), [12, "0", numbers[-1]]):
        checks = _match_row_ids(source, canonical, "Synthetic equivalent IDs")
        assert checks["unique"] and checks["order_matches_v1_parquet"] and checks["row_id_mismatches"] == 0

    invalid = (
        [1, True], [np.bool_(False)], [3.0], [1, np.float64(2)], ["1.0"], [-1],
        ["-1"], ["03"], [""], [" 3"], ["+3"], [None], [np.nan], [b"3"], ["１２"],
    )
    for source in invalid:
        _must_reject(
            lambda: _canonical_row_ids(source, "Synthetic invalid IDs"),
            "outside the canonical decimal format",
        )
    for source in ([8, 8], ["8", "8"], [8, "8"]):
        _must_reject(lambda: _canonical_row_ids(source, "Synthetic duplicates"), "duplicate row IDs")
    _must_reject(lambda: _canonical_row_ids([[3, 4]], "Synthetic matrix"), "one-dimensional")
    _must_reject(
        lambda: _match_row_ids(numbers[::-1], canonical, "Synthetic permutation"),
        "row IDs or their order differ",
    )

    routes = np.array([[0, 3], [1, 4], [2, 5]], dtype=np.int32)
    for source in (numbers, np.array(text)):
        checks = _route_regression({"row_ids": source, "routes": routes.copy()}, routes, canonical, "Routes")
        assert checks["route_matrix_exact"] and checks["paths"] == 6
        assert checks["route_entry_mismatches"] == checks["route_row_mismatches"] == 0
    altered = routes.copy()
    altered[0, 0] = 2
    _must_reject(
        lambda: _route_regression({"row_ids": numbers, "routes": altered}, routes, canonical, "Routes"),
        "route matrix differs",
    )

    with TemporaryDirectory(prefix="action_rowid_selftest_") as temp:
        archive = Path(temp) / "predictions.npz"
        edges = np.array([30.0])
        states = np.array([[[1.0, 0.0, 0.0]], [[0.75, 0.25, 0.0]], [[0.5, 0.25, 0.25]]])
        np.savez_compressed(archive, row_ids=numbers, edges=edges, states=states)
        assert _prediction_regression(archive, states, canonical, edges)["row_id_dtype"] == "int64"
        _must_reject(
            lambda: _prediction_regression(archive, states[::-1], canonical, edges),
            "Prediction regression",
        )
        np.savez_compressed(archive, row_ids=np.array(text[::-1]), edges=edges, states=states)
        _must_reject(
            lambda: _prediction_regression(archive, states, canonical, edges),
            "row IDs or their order differ",
        )
    print("Canonical row ID, route and prediction checks passed.")


if __name__ == "__main__":
    run()
