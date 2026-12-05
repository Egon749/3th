"""Summarize audited evaluations and the two prespecified company bootstraps."""

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


PROTOCOL = json.loads(Path(__file__).with_name("protocol.json").read_text())
YEARS = tuple(PROTOCOL["years"])
SCOPES = {"all": YEARS, "2024on": YEARS[1:], **{str(y): (y,) for y in YEARS}}
MONTHS = (0, 6, 12, 18, 24)
REPS = PROTOCOL["bootstrap_reps"]
SEED = PROTOCOL["bootstrap_seed"]
BASE = "B_Base"
PRIMARY = ("E_Strong", "D_Strong")
STATES = ("S", "D", "R", "joint")
METRICS = ("IBS", "Brier", "prediction", "observed")
VALUE_COLUMNS = [f"{metric}_{state}" for metric in METRICS for state in STATES]
IBS_COLUMNS = [f"IBS_{state}" for state in STATES]
MATCH_COLUMNS = ["months", "row_id", "code", "landmark", "h_days"] + [
    f"observed_{state}" for state in STATES
]
REQUIRED_METHODS = (
    BASE, "B_Global_h025", "C_Count_h025", "D_Pooled", "D_Strict", "E_ER", "E_Cautious",
    "D_Strong", "E_Strong", "Strict_at_E", "ER_at_Strict", "Strict_at_EStrong",
    "Canonical_ER", "Canonical_Strict", "OldObj_DStrong", "OldObj_EStrong",
    "Canonical_Old_ER", "Canonical_Old_Strict", "Step_DStrong", "Step_EStrong",
    "Binary_DStrong", "Binary_EStrong", "Recent_D_Strong", "Recent_E_Strong",
    "Recent_Global_h025", "Recent_Count_h025", "Recent_Canonical_ER", "Recent_Canonical_Strict",
    "F_HistoricalER", "F_HistoricalLinear", "Pooled_reference",
)
REGISTERED_PAIRS = (
    PRIMARY,
    ("E_ER", "D_Pooled"), ("E_ER", "Strict_at_E"), ("ER_at_Strict", "D_Strict"),
    ("E_Strong", "Strict_at_EStrong"), ("Canonical_ER", "Canonical_Strict"),
    ("E_Cautious", "E_ER"), ("D_Strict", "D_Pooled"),
    ("D_Strong", "B_Global_h025"), ("D_Strong", "C_Count_h025"),
    ("E_Strong", "B_Global_h025"), ("E_Strong", "C_Count_h025"),
    ("OldObj_DStrong", "D_Strong"), ("OldObj_EStrong", "E_Strong"),
    ("OldObj_EStrong", "OldObj_DStrong"),
    ("Canonical_Old_ER", "Canonical_ER"), ("Canonical_Old_Strict", "Canonical_Strict"),
    ("Canonical_Old_ER", "Canonical_Old_Strict"),
    ("Step_DStrong", "D_Strong"), ("Step_EStrong", "E_Strong"), ("Step_EStrong", "Step_DStrong"),
    ("Binary_DStrong", "D_Strong"), ("Binary_EStrong", "E_Strong"),
    ("Binary_EStrong", "Binary_DStrong"),
    ("Recent_E_Strong", "Recent_D_Strong"), ("Recent_Canonical_ER", "Recent_Canonical_Strict"),
    ("Recent_D_Strong", "Recent_Global_h025"), ("Recent_D_Strong", "Recent_Count_h025"),
    ("Recent_E_Strong", "Recent_Global_h025"), ("Recent_E_Strong", "Recent_Count_h025"),
    ("Recent_D_Strong", "D_Strong"), ("Recent_E_Strong", "E_Strong"),
    ("Recent_Global_h025", "B_Global_h025"), ("Recent_Count_h025", "C_Count_h025"),
    ("Recent_Canonical_ER", "Canonical_ER"), ("Recent_Canonical_Strict", "Canonical_Strict"),
    ("F_HistoricalER", "F_HistoricalLinear"),
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def company_poisson_weights(code, reps=REPS, seed=SEED):
    """Generate the same company weights in development and evaluation."""
    key = int.from_bytes(hashlib.sha256(str(code).encode()).digest()[:8], "big")
    lo32, hi32 = key & 0xFFFFFFFF, key >> 32
    return np.random.default_rng(np.random.SeedSequence([seed, lo32, hi32])).poisson(1, reps)


def _bootstrap_names(annual, year, methods):
    private = annual / "private"
    with np.load(private / "development_scores.npz", allow_pickle=False) as development:
        codes, candidates = development["codes"], development["candidate_ids"]
    with np.load(private / "bootstrap_method_names.npz", allow_pickle=False) as archive:
        names = {family: archive[family] for family in ("D", "E")}
    with np.load(private / "bootstrap_choices.npz", allow_pickle=False) as choices:
        weights = np.column_stack([company_poisson_weights(code) for code in codes])
        _require(
            len(codes) == len(np.unique(codes)) and len(candidates) == len(np.unique(candidates))
            and np.array_equal(choices["codes"], codes) and np.array_equal(choices["candidate_ids"], candidates)
            and np.array_equal(choices["weights"], weights)
            and np.array_equal(choices["weight_totals"], weights.sum(axis=1)),
            f"Year {year} development choices do not use the frozen company Poisson weights.",
        )
        for family, selected in names.items():
            index = choices[family]
            _require(
                selected.shape == index.shape == (REPS,) and selected.dtype.kind == "U"
                and np.isin(selected, methods).all() and index.dtype.kind in "iu"
                and index.min() >= 0 and index.max() < len(candidates)
                and pd.Series(selected).groupby(index).nunique().eq(1).all(),
                f"Year {year} has invalid prelocked {family} bootstrap method names.",
            )
    return names


def _locked_inputs(root):
    lock_path = root / "audit/selection_locked.json"
    lock_digest = _digest(lock_path)
    lock = json.loads(lock_path.read_text())
    _require(lock.get("status") == "locked" and set(lock["years"]) == set(map(str, YEARS)),
             "The finalized lock must cover all deployment years.")
    locked_at = datetime.fromisoformat(lock["locked_at_utc"])
    _require(locked_at.tzinfo is not None, "The finalized lock needs a timezone-aware timestamp.")
    result = {}
    for year in YEARS:
        annual = root / f"year_{year}"
        frozen = lock["years"][str(year)]
        annual_lock_path = annual / "audit/selection_locked.json"
        _require(_digest(annual_lock_path) == frozen["annual_lock_sha256"],
                 f"Year {year} differs from its authenticated annual lock.")
        annual_lock = json.loads(annual_lock_path.read_text())
        annual_at = datetime.fromisoformat(annual_lock["locked_at_utc"])
        _require(annual_lock.get("status") == "locked" and annual_at.tzinfo is not None
                 and annual_at <= locked_at, f"Year {year} was not locked before the all-year lock.")
        entrypoint = json.loads((annual / "audit/full_entrypoint.json").read_text())
        _require(
            entrypoint.get("status") == "passed" and entrypoint["year"] == year
            and entrypoint["selection_lock_sha256"] == lock_digest
            and entrypoint["model_sha256"] == frozen["model_sha256"]
            and entrypoint["all_year_models_locked_before_evaluation"]
            and datetime.fromisoformat(entrypoint["evaluation_started_at_utc"]) >= locked_at,
            f"Year {year} has no passing evaluation tied to the finalized lock.",
        )
        for audit_name in ("verification", "score_check"):
            audit = json.loads((annual / f"audit/{audit_name}.json").read_text())
            _require(audit.get("status") == "passed", f"Year {year} {audit_name} did not pass.")
        for name in ("model", "development_scores", "bootstrap_method_names", "bootstrap_choices"):
            archive = annual / f"private/{name}.npz"
            _require(_digest(archive) == frozen[f"{name}_sha256"],
                     f"Year {year} {name} differs from its locked archive.")

        with np.load(annual / "private/model.npz", allow_pickle=False) as archive:
            methods = archive["methods"].tolist()
            report = archive["report_method"]
            edges = archive["edges"]
        _require(
            isinstance(methods, list) and len(methods) == len(set(methods))
            and all(isinstance(m, str) and re.fullmatch(r"[A-Za-z0-9_]+", m) for m in methods)
            and report.dtype == np.bool_ and report.shape == (len(methods),)
            and methods == entrypoint["methods"],
            f"Year {year} has invalid method reporting metadata or a mismatched evaluation.",
        )
        reported = tuple(method for method, include in zip(methods, report) if include)
        missing = set(REQUIRED_METHODS) - set(reported)
        _require(not missing, f"Year {year} is missing required report methods: {sorted(missing)}.")
        if result:
            first = result[YEARS[0]]["reported"]
            _require(set(reported) == set(first),
                     f"Year {year} reported methods differ: missing={sorted(set(first) - set(reported))}, "
                     f"additional={sorted(set(reported) - set(first))}.")
        names = _bootstrap_names(annual, year, methods)
        result[year] = dict(methods=methods, reported=reported, choices=names, edges=edges,
                            evaluation_weeks=int(entrypoint["weeks"]), directory=annual)
    return result, lock_path, lock_digest


def _company_scores(year, inputs):
    frames = {}
    baseline = None
    protected_columns = ["IBS_D", "Brier_D", "prediction_D"]
    columns = list(dict.fromkeys(["year", "method", *MATCH_COLUMNS, *VALUE_COLUMNS]))
    for method in (BASE, *(m for m in inputs["methods"] if m != BASE)):
        path = inputs["directory"] / f"private/scores_{year}_{method}.parquet"
        weeks = pd.read_parquet(path, columns=columns).sort_values(["months", "row_id"], ignore_index=True)
        weeks["code"] = weeks["code"].astype("string")
        _require(
            len(weeks) > 0 and weeks["year"].eq(year).all() and weeks["method"].eq(method).all()
            and weeks["months"].isin(MONTHS).all() and weeks["code"].notna().all()
            and weeks["row_id"].notna().all() and weeks["landmark"].notna().all()
            and not weeks.duplicated(["months", "row_id"]).any()
            and np.isfinite(weeks[["h_days", *VALUE_COLUMNS]].to_numpy()).all()
            and weeks["h_days"].gt(0).all(),
            f"Invalid scored rows for {year} {method}.",
        )
        if method == BASE:
            baseline = weeks[[*MATCH_COLUMNS, *protected_columns]]
        else:
            _require(weeks[MATCH_COLUMNS].equals(baseline[MATCH_COLUMNS]),
                     f"Scored rows, support, or observed outcomes differ for {year} {method}.")
            _require(np.array_equal(weeks[protected_columns], baseline[protected_columns]),
                     f"Delisting scores or endpoint probabilities differ for {year} {method}.")
        grouped = weeks.groupby(["months", "code"], sort=True)
        frames[method] = grouped[VALUE_COLUMNS].mean().assign(weeks=grouped.size())
    maturity = frames[BASE].groupby(level="months")["weeks"].agg(companies="size", weeks="sum")
    _require(0 in maturity.index, f"Year {year} lacks complete observable-curve scores.")
    if year == 2025:
        _require(18 in maturity.index and tuple(maturity.loc[18]) == (52, 201) and 24 not in maturity.index,
                 "The audited 2025 natural-month samples do not match 52 companies/201 weeks at 18 months "
                 "and no supported 24-month rows.")
    return frames, maturity


def _prediction_identities(year, inputs, pairs):
    predictions = {}
    row_ids = None
    edges = inputs["edges"]
    for method in inputs["reported"]:
        path = inputs["directory"] / f"private/predictions_{year}_{method}.npz"
        with np.load(path, allow_pickle=False) as archive:
            rows, grid, states = (archive[key] for key in ("row_ids", "edges", "states"))
        if row_ids is None:
            row_ids = rows
        _require(
            rows.shape == (inputs["evaluation_weeks"],) and np.array_equal(rows, row_ids)
            and np.array_equal(grid, edges) and states.shape == (len(rows), len(edges), 3)
            and states.dtype == np.float64 and np.isfinite(states).all(),
            f"Prediction rows, grid, or states differ for {year} {method}.",
        )
        predictions[method] = states
    _require(len(np.unique(row_ids)) == len(row_ids), f"Year {year} has repeated prediction row IDs.")

    result = []
    for method, reference in pairs:
        left, right = predictions[method], predictions[reference]
        delta = np.abs(left - right)
        mismatch = (left.view(np.uint64) != right.view(np.uint64)).any(axis=1)
        for i, state in enumerate(STATES):
            state_delta = delta if state == "joint" else delta[:, :, i]
            bitwise_unequal_weeks = int((mismatch.any(axis=1) if state == "joint" else mismatch[:, i]).sum())
            error = float(state_delta.max())
            _require(state != "D" or bitwise_unequal_weeks == 0,
                     f"Year {year} {method} and {reference} disagree on the protected delisting curve.")
            result.append(dict(
                scope=str(year), method=method, reference=reference, state=state,
                exact_equal=error == 0, bitwise_equal=bitwise_unequal_weeks == 0,
                max_abs_error=error, probabilities=state_delta.size, weeks=len(row_ids),
                unequal_weeks=int(np.any(state_delta.reshape(len(row_ids), -1) != 0, axis=1).sum()),
                bitwise_unequal_weeks=bitwise_unequal_weeks,
            ))
    return result


def _pool_companies(annual_frames):
    """Pool multiple deployments by weeks within a company, then give companies equal weight."""
    values = pd.concat(annual_frames).sort_index()
    if values.index.is_unique:
        return values
    weeks = values["weeks"].groupby(level="code").sum()
    weighted = values[VALUE_COLUMNS].mul(values["weeks"], axis=0).groupby(level="code").sum()
    return weighted.div(weeks, axis=0).assign(weeks=weeks)


def _reselection_replicates(annual, company_weeks, choices, poisson):
    """Reuse a company's replicate weight in every applicable deployment."""
    weights = poisson.loc[company_weeks.index].to_numpy().T
    total = np.zeros((REPS, len(STATES)))
    for year, frames in annual.items():
        baseline = frames[BASE]
        codes = baseline.index
        selected = []
        for family in ("E", "D"):
            names, indices = np.unique(choices[year][family], return_inverse=True)
            cube = np.stack([frames[name].loc[codes, IBS_COLUMNS].to_numpy() for name in names])
            selected.append(cube[indices])
        year_weight = weights[:, company_weeks.index.get_indexer(codes)]
        share = baseline["weeks"].div(company_weeks.loc[codes]).to_numpy()
        total += np.einsum("rc,rcs->rs", year_weight * share, selected[0] - selected[1])
    divisor = weights.sum(axis=1)
    valid = divisor > 0
    _require(valid.any(), "No gate-reselection replicate has positive evaluation company weight.")
    return total[valid] / divisor[valid, None]


def _summaries(company, reported, choices, pairs):
    scores, fixed, reselection = [], [], []
    all_codes = sorted(set().union(*(set(frames[BASE].index.get_level_values("code"))
                                    for frames in company.values())))
    poisson = pd.DataFrame([company_poisson_weights(code) for code in all_codes], index=all_codes)
    annual_by_month = {
        months: {
            year: {method: frame.xs(months, level="months") for method, frame in frames.items()}
            for year, frames in company.items() if months in frames[BASE].index.get_level_values("months")
        }
        for months in MONTHS
    }
    for scope, years in SCOPES.items():
        for months, annual in annual_by_month.items():
            observed = {year: annual[year] for year in years if year in annual}
            if not observed:
                continue
            groups = {method: _pool_companies([frames[method] for frames in observed.values()])
                      for method in reported}
            baseline = groups[BASE]
            _require(all(group.index.equals(baseline.index) and group["weeks"].equals(baseline["weeks"])
                         for group in groups.values()), f"Companies or weekly counts differ in {scope}/{months}.")
            n = len(baseline)
            rng = np.random.default_rng(np.random.SeedSequence([SEED, months, sum(years)]))
            draw = rng.integers(n, size=(REPS, n))
            meta = dict(scope=scope, months=months, years_scored="/".join(map(str, observed)),
                        companies=n, weeks=int(baseline["weeks"].sum()))
            for method, frame in groups.items():
                means = frame[VALUE_COLUMNS].mean()
                for state in STATES:
                    metrics = {metric: means[f"{metric}_{state}"] for metric in METRICS}
                    pred, obs = metrics["prediction"], metrics["observed"]
                    scores.append(dict(meta, method=method, state=state, **metrics,
                                       O_over_E=obs / pred if pred > 0 else np.nan))

            for method, reference in pairs:
                left, right = groups[method][IBS_COLUMNS], groups[reference][IBS_COLUMNS]
                delta = left.to_numpy() - right.to_numpy()
                low, high = np.quantile(delta[draw].mean(axis=1), (0.025, 0.975), axis=0)
                for state, denominator, difference, lo, hi in zip(
                    STATES, right.mean(), delta.mean(axis=0), low, high
                ):
                    fixed.append(dict(meta, method=method, reference=reference, state=state,
                                      difference=difference, relative=difference / denominator if denominator > 0 else np.nan,
                                      CI_low=lo, CI_high=hi, bootstrap_reps=REPS,
                                      bootstrap="fixed_model_paired_company"))

            method, reference = PRIMARY
            delta = groups[method][IBS_COLUMNS] - groups[reference][IBS_COLUMNS]
            draws = _reselection_replicates(observed, baseline["weeks"], choices, poisson)
            low, high = np.quantile(draws, (0.025, 0.975), axis=0)
            for state, difference, lo, hi, bootstrap_mean in zip(STATES, delta.mean(), low, high, draws.mean(axis=0)):
                reselection.append(dict(meta, method=method, reference=reference, state=state,
                                        difference=difference, CI_low=lo, CI_high=hi, bootstrap_mean=bootstrap_mean,
                                        bootstrap_reps=REPS, valid_replicates=len(draws),
                                        bootstrap="company_poisson_with_gate_reselection"))
    return scores, fixed, reselection


def _scope_identities(annual):
    data = pd.DataFrame(annual)
    combined = []
    for scope in ("all", "2024on"):
        group = data[data["scope"].isin(map(str, SCOPES[scope]))].groupby(["method", "reference", "state"])
        aggregate = group.agg(
            exact_equal=("exact_equal", "all"), bitwise_equal=("bitwise_equal", "all"),
            max_abs_error=("max_abs_error", "max"), probabilities=("probabilities", "sum"), weeks=("weeks", "sum"),
            unequal_weeks=("unequal_weeks", "sum"), bitwise_unequal_weeks=("bitwise_unequal_weeks", "sum"),
        ).reset_index()
        combined.append(aggregate.assign(scope=scope))
    return pd.concat([data, *combined], ignore_index=True)


def _development_cv(root):
    paths = [root / f"year_{year}/results/development_cv_summary.csv" for year in YEARS]
    if not any(path.is_file() for path in paths):
        return None
    _require(all(path.is_file() for path in paths), "The development CV summaries do not cover every year.")
    frames = []
    for year, path in zip(YEARS, paths):
        frame = pd.read_csv(path)
        _require(not set(frame.columns).intersection({"code", "company_id", "row_id", "landmark"}),
                 f"Year {year} CV summary contains private identifiers.")
        _require("year" not in frame or frame["year"].eq(year).all(), f"CV summary has the wrong year at {path}.")
        frames.append(frame.assign(year=year))
    return pd.concat(frames, ignore_index=True)


def _development_lineage(root):
    paths = [root / f"cache/year_{year}/audit/data_adapter.json" for year in YEARS]
    if not all(path.is_file() for path in paths):
        return None
    audits = [json.loads(path.read_text()) for path in paths]
    counts = {str(year): int(audit["development_companies"]) for year, audit in zip(YEARS, audits)}
    lineage = audits[0]["cross_year_role_lineage"]
    _require(
        all(audit.get("status") == "passed" and audit["year"] == year
            and audit["cross_year_role_lineage"] == lineage for year, audit in zip(YEARS, audits))
        and lineage["development_company_years"] == sum(counts.values()),
        "The development-role lineage audits disagree.",
    )
    return {
        "companies_by_year": counts,
        "company_years": int(lineage["development_company_years"]),
        "distinct_companies": int(lineage["development_distinct_companies"]),
    }


def run(run_root):
    """Publish aggregate tables after all annual outer evaluations have passed."""
    root = Path(run_root)
    output = root / "compare"
    private_scores = root / "private/company_scores.parquet"
    for path in (output, private_scores):
        if path.exists():
            raise FileExistsError(path)
    inputs, lock_path, lock_digest = _locked_inputs(root)
    reported = inputs[YEARS[0]]["reported"]
    pairs = tuple(dict.fromkeys([(method, BASE) for method in reported if method != BASE] + list(REGISTERED_PAIRS)))
    company, maturity, identities = {}, {}, []
    for year, metadata in inputs.items():
        company[year], maturity[year] = _company_scores(year, metadata)
        identities.extend(_prediction_identities(year, metadata, pairs))
    scores, fixed, reselection = _summaries(company, reported, {y: inputs[y]["choices"] for y in YEARS}, pairs)
    development = _development_cv(root)
    audit = dict(
        status="passed", selection_lock_sha256=lock_digest, all_year_evaluations_passed=True,
        evaluation_weeks=sum(metadata["evaluation_weeks"] for metadata in inputs.values()),
        rows_company_observations_and_horizons_matched=True, delisting_predictions_bitwise_identical=True,
        company_equal_after_week_mean=True, months_zero_means_complete_observable_curve=True,
        unsupported_windows_left_unfilled=True, bootstrap_reps=REPS, bootstrap_seed=SEED,
        fixed_model_bootstrap="paired equal-size company resampling with replacement within each scope and window",
        selection_bootstrap="one Poisson(1) weight per company and replicate across development and evaluation years",
        selection_bootstrap_development_weights_reproduced_exactly=True,
        selection_bootstrap_point_estimate="original locked E_Strong minus D_Strong",
        selection_bootstrap_interval="gate selection conditional on the original forests, B/T and evidence panels",
        retrospective=True, no_multiple_comparison_adjustment=True,
        development_cv_summary_provided=development is not None, reported_methods=list(reported),
        development_lineage=_development_lineage(root),
        bootstrap_only_method_counts={str(y): len(meta["methods"]) - len(meta["reported"]) for y, meta in inputs.items()},
        comparisons=len(pairs),
        maturity=[dict(year=y, months=int(months), companies=int(row["companies"]), weeks=int(row["weeks"]))
                  for y, table in maturity.items() for months, row in table.iterrows()],
    )
    public = {
        "scores": pd.DataFrame(scores), "paired_comparisons": pd.DataFrame(fixed),
        "reselection_uncertainty": pd.DataFrame(reselection), "prediction_identity": _scope_identities(identities),
    }
    if development is not None:
        public["development_cv_summary"] = development

    with TemporaryDirectory(prefix=".prepare-compare-", dir=root) as temporary:
        stage = Path(temporary)
        for name, table in public.items():
            table.to_csv(stage / f"{name}.csv", mode="x", index=False)
        summary = pd.concat([
            frame.reset_index().assign(year=y, method=method)
            for y, frames in company.items() for method, frame in frames.items()
        ], ignore_index=True)
        private_stage = stage / private_scores.name
        summary.to_parquet(private_stage, index=False)
        private_stage.chmod(0o600)
        audit_path = stage / "comparison_check.json"
        audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n")
        _require(_digest(lock_path) == lock_digest, "The all-year lock changed during comparison.")
        output.mkdir(exist_ok=False, mode=0o700)
        private_scores.parent.mkdir(exist_ok=True, mode=0o700)
        os.link(private_stage, private_scores)
        for name in public:
            (stage / f"{name}.csv").replace(output / f"{name}.csv")
        audit_path.replace(output / audit_path.name)
    print(f"COMPARE PASSED {len(scores)} scores, {len(fixed)} fixed comparisons, {len(reselection)} reselection rows",
          flush=True)
    return audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    run(parser.parse_args().run)
