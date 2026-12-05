"""Exercise registered E06 selection, bridge controls and locking on synthetic caches."""

from argparse import ArgumentParser
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

import select_context as context

sys.path.insert(0, str(context.MAIN))
from compare import company_poisson_weights
from evaluate import _verify_lock
from select_selftest import _write_fixture


def _main_fixture(main):
    (main / "audit").mkdir(parents=True)
    (main / "compare").mkdir()
    fake_lock = main / "audit/selection_locked.json"
    context.engine.js(fake_lock, dict(
        status="locked", years={str(year): {} for year in context.YEARS},
        protocol_sha256=context.engine.digest(context.MAIN / "protocol.json"),
    ))
    context.engine.js(main / "audit/preservation_after.json", dict(status="passed", unchanged=True))
    context.engine.js(main / "compare/comparison_check.json", dict(
        status="passed", selection_lock_sha256=context.engine.digest(fake_lock), all_year_evaluations_passed=True,
    ))
    (main / "compare/paired_comparisons.csv").write_text("synthetic_fixture,only\n")


def _cache_fixture(main, run, year, cohorts):
    _write_fixture(main, year, cohorts)
    source = main / f"cache/year_{year}/private"
    out = run / f"cache/year_{year}"
    private = out / "private"
    private.mkdir(parents=True)
    (out / "audit").mkdir()
    shutil.copyfile(source / "development.npz", private / "development.npz")
    panel = pd.read_parquet(source / "leaf_panel_gains.parquet")
    panel = panel.loc[panel.direction.eq("linear") & panel.h.eq(context.STEP)].copy()
    variants = []
    for background, factor in (("context", 2.0), ("bridge", 0.4)):
        part = panel.assign(background=background)
        part["mean_joint"] *= factor
        part["mean_raw_joint"] = part["mean_joint"] / context.TREE_COUNT
        part["std_raw_joint"] = part["std_joint"] / context.TREE_COUNT
        variants.append(part)
    pd.concat(variants, ignore_index=True).to_parquet(private / "panel_gains.parquet", index=False)
    company = pd.read_parquet(source / "leaf_company_gains.parquet").assign(leaf=0)
    pd.concat([company.assign(background=name) for name in context.BACKGROUNDS], ignore_index=True).to_parquet(
        private / "company_gains.parquet", index=False,
    )
    registration = context.engine._load_json(run / "audit/registered_protocol.json")
    bridge = run / "audit/bridge_registration.json"
    context.engine.js(out / "audit/context_cache.json", dict(
        status="passed", year=year, h=context.STEP, source_number_trees=context.TREE_COUNT,
        gain_scale_to_gate_units=context.TREE_COUNT, main_run=str(main), backgrounds=list(context.BACKGROUNDS),
        protocol_sha256=registration["protocol_sha256"],
        main_comparison_sha256=registration["main_comparison_sha256"],
        main_selection_lock_sha256=registration["main_model_lock_sha256"],
        bridge_protocol_sha256=context.engine.digest(context.HERE / "bridge_protocol.json"),
        bridge_registration_sha256=context.engine.digest(bridge),
        main_development_sha256=context.engine.digest(private / "development.npz"),
        original_membership_equal=True, original_action_support_equal=True,
        all_background_trees_company_oob=True, every_action_tree_in_its_company_oob_background=True,
        inputs_unchanged=True, test_labels_opened=False, forests_trained=0,
    ))
    return panel


def _driver(stage, main, run, dummy, year=None):
    command = [
        sys.executable, "-B", str(context.HERE / "driver.py"), stage, "--run", str(run),
        "--main-run", str(main), "--v1-root", str(dummy), "--curve-run", str(dummy), "--protected-run", str(dummy),
    ]
    if year is not None:
        command.extend(["--year", str(year)])
    subprocess.run(command, check=True)


def _must_fail(func, error, contains=None):
    try:
        func()
    except error as exception:
        assert contains is None or contains in str(exception)
        return
    raise AssertionError("An invalid exploratory-stage request succeeded.")


def _verify_year(run, year, codes, original_panels):
    out = run / f"year_{year}"
    audit = context.engine._load_json(out / "audit/development.json")
    assert audit["status"] == "passed" and audit["candidate_count"] == 666
    assert len(audit["independently_checked_nonreport_candidates"]) == 8
    with np.load(out / "private/model.npz", allow_pickle=False) as model:
        names = model["methods"].tolist()
        assert tuple(model["methods"][model["report_method"]]) == context.REPORT_METHODS
        assert np.all(model["direction"] == "linear") and model["same_action"].all()
        for name in ("B_Base", "B_Global_h025", "C_Count_h025"):
            assert model["evidence_background"][names.index(name)] == "shared"
        for name in ("D_Strong", "E_Strong", "Canonical_ER", "Canonical_Strict"):
            assert model["evidence_background"][names.index(name)] == "context"
            assert model["evidence_background"][names.index(f"Bridge_{name}")] == "bridge"
        curves = model["curves"]
        assert (curves[..., 1] == curves[0, ..., 1]).all()
        if year == 2024:
            assert (curves == curves[0]).all()
        else:
            assert not np.array_equal(curves[names.index("Canonical_ER")],
                                      curves[names.index("Bridge_Canonical_ER")])
        n = original_panels.groupby("leaf").n_action.sum().sort_index().to_numpy()
        assert np.array_equal(model["leaf_gate"][names.index("C_Count_h025")], n / (n + 5))
    with np.load(out / "private/bootstrap_choices.npz", allow_pickle=False) as choices:
        expected = np.column_stack([company_poisson_weights(code) for code in codes])
        assert np.array_equal(choices["weights"], expected) and np.array_equal(choices["codes"], codes)
        candidates = choices["candidate_ids"]
        with np.load(out / "private/bootstrap_method_names.npz", allow_pickle=False) as bootstrap_names:
            for key in ("D", "E", "Bridge_D", "Bridge_E"):
                assert choices[key].shape == (1000,) == bootstrap_names[key].shape
                assert np.isin(bootstrap_names[key], names).all()
                picked_bridge = np.char.find(candidates[choices[key]], "_bridge_paired_") >= 0
                assert np.all(picked_bridge == key.startswith("Bridge_"))
    ledger = pd.read_csv(out / "results/development_candidates.csv")
    assert len(ledger) == 666 and ledger.candidate_id.is_unique
    assert set(ledger.background) == {"context", "bridge", "shared"}
    grouped = ledger.loc[ledger.registered_pools.notna()].groupby("background").size()
    assert grouped["context"] == grouped["bridge"] == 328
    cv = pd.read_parquet(out / "private/development_cv_company.parquet")
    assert cv.procedure.nunique() == 8 and cv.groupby("code").fold.nunique().eq(1).all()
    return audit, dict(cv[["code", "fold"]].drop_duplicates().itertuples(index=False, name=None))


def run():
    with TemporaryDirectory(prefix="e06_selector_selftest_") as directory:
        root = Path(directory)
        main, dummy = root / "main", root / "unused_input"
        run = main / "exploratory_context"
        dummy.mkdir()
        _main_fixture(main)
        _driver("initialize", main, run, dummy)
        codes = np.asarray([f"test_{index:03d}" for index in range(45)])
        cohorts = {2023: codes[:28], 2024: codes[10:39], 2025: codes[21:]}
        original = {year: _cache_fixture(main, run, year, cohorts[year]) for year in context.YEARS}
        _driver("freeze-development", main, run, dummy)
        _must_fail(lambda: _verify_lock(run / "year_2023", 2023), FileNotFoundError)
        cache_file = run / "cache/year_2023/private/panel_gains.parquet"
        original_bytes = cache_file.read_bytes()
        bad = pd.read_parquet(cache_file)
        change = bad.background.eq("bridge") & bad.n_action.gt(0)
        bad.loc[change, "mean_joint"] *= context.TREE_COUNT
        bad.to_parquet(cache_file, index=False)
        _must_fail(lambda: context.develop(run, 2023), ValueError, "96-fold")
        cache_file.write_bytes(original_bytes)
        parent_path = main / "audit/selection_locked.json"
        parent_bytes = parent_path.read_bytes()
        parent_path.write_bytes(parent_bytes + b"\n")
        _must_fail(lambda: context.develop(run, 2023), ValueError, "immutable parent")
        parent_path.write_bytes(parent_bytes)

        _driver("develop", main, run, dummy, 2023)
        _must_fail(lambda: context.lock_all(run), FileNotFoundError)
        for year in context.YEARS[1:]:
            _driver("develop", main, run, dummy, year)
        _driver("lock", main, run, dummy)
        _verify_lock(run / "year_2025", 2025)
        _must_fail(lambda: context.lock_all(run), ValueError, "already exists")
        assert parent_path.read_bytes() == parent_bytes
        audits, folds = [], {}
        for year in context.YEARS:
            audit, assigned = _verify_year(run, year, cohorts[year], original[year])
            audits.append(audit)
            for code, fold in assigned.items():
                assert folds.setdefault(code, fold) == fold
        return dict(status="passed", synthetic=True, years=list(context.YEARS), grid_candidates_per_year=656,
                    candidates_per_year=666, report_methods=len(context.REPORT_METHODS),
                    maximum_integrated_score_error=max(audit["direct_forest_score_error_max"] for audit in audits),
                    both_backgrounds_keep_paired_bootstrap_weights=True,
                    parent_freeze_and_already_scaled_gate_units_verified=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run()
    if args.output is not None:
        context.engine.js(args.output, result)
    print(json.dumps(result))
