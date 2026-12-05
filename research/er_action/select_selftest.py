"""Exercise the annual selector and all-year lock with synthetic development caches."""

from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from compare import _bootstrap_names, company_poisson_weights as comparison_weights
from evaluate import _verify_lock
import select_gates as select


def _write_fixture(root, year, company_names):
    rng = np.random.default_rng(year)
    cache = root / f"cache/year_{year}"
    (cache / "private").mkdir(parents=True)
    (cache / "audit").mkdir()
    leaves = 7
    edges = np.arange(30, 151, 30)
    codes = np.repeat(company_names, np.resize([1, 2, 4], len(company_names)))
    routes = rng.integers(leaves, size=(len(codes), 96))
    horizon = rng.uniform(20, edges[-1], len(codes))
    event = rng.integers(0, 3, len(codes))
    time = np.where(event > 0, rng.uniform(1, edges[-1] + 30, len(codes)), horizon)
    delisting = np.tile(np.array([0.04, 0.06, 0.09, 0.11, 0.13]), (leaves, 1))
    recovery = np.tile(np.array([0.05, 0.11, 0.20, 0.26, 0.32]), (leaves, 1))
    base = np.stack((1 - delisting - recovery, delisting, recovery), axis=2)
    changes = np.linspace(-0.2, 0.3, leaves)[:, None] * np.linspace(0.01, 0.08, len(edges))
    changes[-1] = 0
    recent = base.copy()
    recent[..., 0] -= changes
    recent[..., 2] += changes
    target = base.copy() if year == 2024 else recent.copy()
    np.savez_compressed(cache / "private/development.npz", B=base, T=target, T_recent=recent,
                        edges=edges, codes=codes, routes=routes, horizon=horizon, time=time, event=event,
                        Pooled_AJ=base, Protected_ER_increment=0.5 * (base + recent),
                        Protected_linear_increment=0.75 * base + 0.25 * recent)
    panel_codes = [f"panel_{panel}_{i}" for panel in range(2) for i in range(9)]
    pd.DataFrame({"code": panel_codes, "panel": np.repeat([0, 1], 9)}).to_parquet(
        cache / "private/leaf_company_gains.parquet", index=False
    )
    table = []
    for direction in select.TARGETS:
        for h in select.PROTOCOL["h_values"]:
            for leaf in range(leaves):
                for panel in range(2):
                    n = 0 if leaf == leaves - 1 or (direction == "linear" and year == 2024) else (
                        0 if leaf == 0 and panel == 1 else leaf + panel + 1
                    )
                    gain = (-1 if leaf == 2 and panel else 1) * (leaf + 1) * 0.005 * h
                    table.append(dict(leaf=leaf, panel=panel, direction=direction, h=h, n_present=n + 1,
                                      n_scorable=n + 1, n_action=n, mean_joint=gain if n else np.nan,
                                      std_joint=0.005 * h if n >= 2 else np.nan))
    pd.DataFrame(table).to_parquet(cache / "private/leaf_panel_gains.parquet", index=False)
    select.js(cache / "audit/data_adapter.json", dict(
        status="passed", year=year, leaf_count=leaves, old_certify_role_used_for_new_development=True,
        old_certify_retroactively_viewed=True, old_oof_held_excluded_from_fixed_fold_forests=True,
        panel_counts_match_old_r_independent_raw_oob_counts=True, old_oof_train_scores_used_for_new_validation=False,
        development_weeks=len(codes), development_companies=len(company_names),
        test_labels_opened=False, forests_trained=0, inputs_unchanged=True,
    ))


def _must_fail(fn, error):
    try:
        fn()
    except error:
        return
    raise AssertionError(f"{fn} should have failed.")


def _driver(stage, root, year=None):
    command = [sys.executable, "-B", str(select.HERE / "driver.py"), stage, "--run", str(root)]
    if year is not None:
        command += ["--year", str(year)]
    subprocess.run(command, check=True)


def run():
    """Validate scoring, CV membership, bootstrap aliases and the lock boundary."""
    with TemporaryDirectory(prefix="action_gate_selftest_") as directory:
        root = Path(directory)
        (root / "audit").mkdir()
        select.js(root / "audit/registered_protocol.json", dict(
            protocol=select.PROTOCOL, registry=select._load_json(select.HERE / "experiment_registry.json"),
            protocol_sha256=select.digest(select.HERE / "protocol.json"),
        ))
        select.js(root / "audit/development_source_freeze.json", dict(
            files=[dict(path=name, sha256=select.digest(select.HERE / name)) for name in (
                "select_gates.py", "select_selftest.py", "protocol.json", "experiment_registry.json", "gates.py",
            )],
        ))
        names = np.asarray([f"test_{i:03d}" for i in range(45)])
        cohorts = {2023: names[:28], 2024: names[10:39], 2025: names[21:]}
        for year in select.YEARS:
            _write_fixture(root, year, cohorts[year])
        _must_fail(lambda: _verify_lock(root / "year_2023", 2023), FileNotFoundError)
        for year in select.YEARS[:2]:
            _driver("develop", root, year)
        _must_fail(lambda: select.lock_all(root), FileNotFoundError)
        _driver("develop", root, select.YEARS[-1])
        results = [select._load_json(root / f"year_{year}/audit/development.json") for year in select.YEARS]
        _must_fail(lambda: select.develop(root, 2023), ValueError)

        shared_fold = {}
        for year, result in zip(select.YEARS, results):
            out = root / f"year_{year}"
            assert result["candidate_count"] == 2313
            assert len(result["independently_checked_nonreport_candidates"]) == 28
            assert result["canonical_er_strict_at_most_one_active_max_gate_error"] < 1e-12
            assert result["direct_forest_score_error_max"] < 1e-12
            with np.load(out / "private/bootstrap_choices.npz", allow_pickle=False) as boot:
                assert np.array_equal(boot["codes"], cohorts[year])
                expected_weights = np.column_stack([comparison_weights(code) for code in cohorts[year]])
                assert np.array_equal(boot["weights"], expected_weights)
                for family in ("D", "E"):
                    assert boot[family].shape == (1000,)
            with np.load(out / "private/model.npz", allow_pickle=False) as model:
                _bootstrap_names(out, year, model["methods"])
                names = model["methods"][model["report_method"]]
                assert tuple(names) == select.REPORT_METHODS
                base_d = model["curves"][0, ..., 1]
                assert (model["curves"][..., 1] == base_d).all()
                if year == 2024:
                    names = model["methods"].tolist()
                    for method in ("D_Strong", "E_Strong", "Canonical_ER", "B_Global_h025"):
                        assert np.array_equal(model["curves"][0], model["curves"][names.index(method)])
                    assert not np.array_equal(model["curves"][0], model["curves"][names.index("Recent_Global_h025")])
            cv = pd.read_parquet(out / "private/development_cv_company.parquet")
            fold_rows = pd.read_csv(out / "results/development_cv_folds.csv")
            ledger = pd.read_csv(out / "results/development_candidates.csv").fillna({"registered_pools": ""})
            with np.load(out / "private/development_scores.npz", allow_pickle=False) as estimates:
                score = estimates["scores"][:, :, 3]
                order = {name: ix for ix, name in enumerate(estimates["codes"])}
            for procedure in ("D_Strong", "E_Strong", "Binary_DStrong", "Recent_E_Strong"):
                pool = ledger[ledger.registered_pools.str.split("|").apply(lambda p: procedure in p)]
                for row in fold_rows.loc[fold_rows.procedure.eq(procedure)].itertuples(index=False):
                    held = cv.loc[cv.procedure.eq(procedure) & cv.fold.eq(row.fold), "code"]
                    keep = ~np.isin(cohorts[year], held)
                    risk = score[pool.candidate_index][:, keep].mean(axis=1)
                    tied = pool[np.isfinite(risk) & (risk <= risk.min() + select.LOSS_TIE)]
                    expected = tied.sort_values(["mean_leaf_alpha", "candidate_id"]).iloc[0]
                    assert row.candidate_id == expected.candidate_id
                    assert abs(row.held_IBS - score[expected.candidate_index, [order[c] for c in held]].mean()) < 1e-12
            assert cv.groupby("code").fold.nunique().eq(1).all()
            for code, fold in cv[["code", "fold"]].drop_duplicates().itertuples(index=False):
                assert shared_fold.setdefault(code, fold) == fold
            diag = pd.read_parquet(out / "private/gate_diagnostics.parquet")
            disabled = diag.rule_disabled & (diag.n0 > 0)
            assert not diag.loc[disabled, "active0"].any()
            assert not diag.loc[disabled, "neutral0"].any()
        saved = root / "year_2025/private/bootstrap_method_names.npz"
        original = saved.read_bytes()
        saved.write_bytes(original + b"tampered")
        _must_fail(lambda: select.lock_all(root), ValueError)
        saved.write_bytes(original)
        _driver("lock", root)
        lock = select._load_json(root / "audit/selection_locked.json")
        assert lock["development_companies_distinct"] == 45
        assert set(lock["years"]) == {"2023", "2024", "2025"}
        _verify_lock(root / "year_2025", 2025)
        _must_fail(lambda: select.lock_all(root), ValueError)
        return dict(status="passed", years=list(select.YEARS), synthetic=True,
                    candidates_per_year=results[0]["candidate_count"],
                    max_score_error=max(result["direct_forest_score_error_max"] for result in results))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run()
    if args.output:
        select.js(args.output, result)
    print(json.dumps(result))
