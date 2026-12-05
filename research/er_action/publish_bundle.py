"""Stage public run outputs and verify an offline reproduction ZIP."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


HERE = Path(__file__).resolve().parent
YEARS = tuple(json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))["years"])
ZIP_NAME = "fdrsf_action_evidence_er_v1_20261205_public.zip"
MANIFEST_NAME = "PACKAGE_MANIFEST.json"
OUTPUTS = ("er_action_results", "er_action_compare", "er_action_delivery")
SOURCES = ("er_action", "er_curve", "er_protected", "er_safe", "code", "vendor")
CONTEXT_NAME = "exploratory_context"
CONTEXT_SOURCE = Path("research/er_action_context")
SKIP_DIRS = {"private", "__pycache__", ".git", ".venv", "venv"}
PRIVATE_SUFFIXES = {
    ".npy", ".npz", ".parquet", ".pkl", ".pickle", ".joblib", ".pyc", ".arrow", ".feather",
    ".h5", ".hdf", ".hdf5", ".sqlite", ".db", ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z",
}
SOURCE_SUFFIXES = {".py", ".sh", ".slurm", ".json", ".toml", ".yaml", ".yml", ".cfg", ".ini", ".md", ".txt"}
SOURCE_NAMES = {"LICENSE", "NOTICE", "README", "Makefile"}
LOG_SUFFIXES = {".log", ".out", ".err", ".stdout", ".stderr"}
PUBLIC_SUFFIXES = LOG_SUFFIXES | {
    ".csv", ".tsv", ".json", ".md", ".txt", ".png", ".svg", ".pdf", ".jpg", ".jpeg", ".webp", ".html",
}
PRIVATE_STEMS = {
    "archived_panel_rows", "company_roles", "company_scores", "company_loss_decomposition",
    "development_cv_company", "input_hashes", "leaf_company_gains", "selected_company_gains",
    "selection_and_input_hashes", "support_company_detail", "support_path_detail", "test_routes",
}
IDENTIFIERS = {
    "code", "codes", "rowid", "rowids", "rowkey", "recordid", "company", "firm", "companyid", "companyids",
    "companycode", "companycodes", "firmid", "firmids", "firmcode", "firmcodes", "companyname", "firmname",
    "companyhash", "firmhash", "entityid", "subjectid", "pseudonym", "ticker", "tickers", "stockcode",
    "stockcodes", "securitycode", "cusip", "isin", "landmark", "observedat", "annualevent", "annualtime",
    "labelcutoff", "administrativecutoff", "eventdate", "exitdate", "entrydate", "delistingdate", "recoverydate",
    "公司代码", "企业代码", "股票代码", "证券代码", "公司名称", "企业名称", "公司编号", "企业编号", "行编号",
}
TRACE_IDENTIFIER = re.compile(
    r"\b(?:row[_ -]?ids?|company[_ -]?(?:ids?|codes?)|firm[_ -]?(?:ids?|codes?)|ticker|stock[_ -]?code|"
    r"(?<!exit )(?<!error )(?<!status )(?<!return )code)"
    r"['\"]?\s*(?:[:=]\s*|\s{2,})['\"]?(?:[A-Za-z]{0,3}[0-9][A-Za-z0-9._-]{2,})\b",
    re.IGNORECASE,
)
CASE = "Example_01"
CASE_CURVE = Path("research/er_action_compare/examples/results/case_curve.csv")
CASE_JSON = CASE_CURVE.with_name("case_example.json")
CASE_COLUMNS = ["example", "curve", "elapsed_day", "S", "D", "R"]
CASE_CURVES = {"B", "T", "U_h", "Canonical_ER", "Canonical_Strict"}
REVISION_ARCHIVES = Path("audit/source_revisions")
REVISION_MEMBER_DIR = Path("research/er_action_compare") / REVISION_ARCHIVES


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path, content):
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def _field_name(value):
    return "".join(char for char in value.casefold() if char.isalnum())


def _files(root):
    """Walk only real public directories and omit known restricted formats."""
    _require(root.is_dir() and not root.is_symlink(), f"Expected a real directory: {root}.")
    for directory, subdirectories, files in root.walk():
        subdirectories[:] = sorted(name for name in subdirectories if name.casefold() not in SKIP_DIRS)
        for name in sorted(files):
            path = directory / name
            if name.casefold() in SKIP_DIRS or path.suffix.casefold() in PRIVATE_SUFFIXES:
                continue
            _require(not path.is_symlink() and path.is_file(), f"Unexpected linked or nonregular file: {path}.")
            yield path


def _status(path, status="passed"):
    _require(path.is_file() and not path.is_symlink(), f"Required audit is missing or linked: {path}.")
    record = _json(path)
    _require(isinstance(record, dict) and record.get("status") == status,
             f"Expected {status!r} audit status at {path}.")
    return record


def _verify_audits(root, main_lock_sha=None):
    audit = root / "audit"
    selection = audit / "selection_locked.json"
    lock = _status(selection, "locked")
    lock_sha = _digest(selection)
    _require(lock.get("all_years_locked_before_outer_scoring") is True
             and set(lock["years"]) == set(map(str, YEARS)), "The all-year lock is incomplete.")
    contextual = main_lock_sha is not None
    if not contextual:
        for name in ("baseline_anchor_check", "gates_selftest", "preservation_before"):
            _status(audit / f"{name}.json")
        _require(_status(audit / "preservation_after.json").get("unchanged") is True,
                 "The after-run preservation audit lacks an unchanged result.")
    comparison = _status(root / "compare/comparison_check.json")
    _require(comparison.get("selection_lock_sha256") == lock_sha, "The comparison audit references a different lock.")
    if contextual:
        _require(lock.get("main_model_lock_sha256") == comparison.get("main_model_lock_sha256") == main_lock_sha
                 and comparison.get("post_main_outcome_inspired") is True and comparison.get("experiment_id") == "E06",
                 "E06 audit does not identify the parent and the retrospective comparison.")
        for key in ("bridge_registration_sha256", "bridge_protocol_sha256", "protocol_sha256", "main_comparison_sha256"):
            _require(comparison.get(key) == lock[key], f"E06 audit references a different {key}.")
    roots = [audit]
    for year in YEARS:
        cache_audit = root / f"cache/year_{year}/audit"
        annual_audit = root / f"year_{year}/audit"
        expected = lock["years"][str(year)]
        cache_name = "context_cache.json" if contextual else "data_adapter.json"
        _require(_status(cache_audit / cache_name).get("year") == year,
                 f"Cache audit does not match year {year}.")
        annual_lock = annual_audit / "selection_locked.json"
        annual_record = _status(annual_lock, "locked")
        _require(annual_record.get("year") == year
                 and _digest(annual_lock) == expected["annual_lock_sha256"],
                 f"Year {year} has a mismatched annual lock.")
        development = annual_audit / "development.json"
        _require(_status(development).get("year") == year
                 and _digest(development) == annual_record["development_sha256"],
                 f"The locked development audit for {year} differs from its receipt.")
        for name in ("verification", "score_check"):
            _status(annual_audit / f"{name}.json")
        for name in ("full_entrypoint",) if contextual else ("full_entrypoint", "support_diagnostics"):
            checked = _status(annual_audit / f"{name}.json")
            _require(checked.get("year") == year and checked.get("selection_lock_sha256") == lock_sha
                     and checked.get("model_sha256") == expected["model_sha256"],
                     f"Year {year} {name} audit references a different model or lock.")
        roots.extend((cache_audit, annual_audit))

    failed_jobs = []
    for directory in roots:
        for path in _files(directory):
            if path.suffix.casefold() != ".json":
                continue
            record = _json(path)
            if not isinstance(record, dict) or "status" not in record:
                continue
            status = record["status"]
            if (path.parent == audit / "jobs" and status == "failed"
                    and {"job_id", "stage", "year", "exit_code"} <= record.keys() and record["exit_code"] != 0):
                failed_jobs.append(path.name)
                continue
            wanted = "locked" if path.name == "selection_locked.json" else "passed"
            _require(status == wanted, f"Unexpected audit status {status!r} at {path}.")
    return lock_sha, failed_jobs


def _check_table(path, member):
    separator = "\t" if path.suffix.casefold() == ".tsv" else ","
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, delimiter=separator, strict=True)
        header = next(rows, [])
        fields = [_field_name(name) for name in header]
        _require(bool(fields) and all(fields) and len(set(fields)) == len(fields),
                 f"Invalid or ambiguous aggregate table headers at {member}.")
        denied = set(fields) & (IDENTIFIERS | {"id", "index", "name", "symbol", "identifier"})
        _require(not denied and not any(field.startswith("unnamed") for field in fields),
                 f"Sensitive identifier or unlabeled index in {member}: {sorted(denied)}.")
        _require("example" not in fields or member == CASE_CURVE,
                 f"Unexpected example identifier in {member}.")
        if member == CASE_CURVE:
            _require(header == CASE_COLUMNS, f"Unexpected aggregate example columns at {member}.")
            points = dict.fromkeys(CASE_CURVES, 0)
            for row in rows:
                _require(len(row) == len(header) and row[0] == CASE and row[1] in CASE_CURVES,
                         f"Unexpected company or series in {member}.")
                curve = row[1]
                values = [float(value) for value in row[3:]]
                _require(int(row[2]) == 30 * points[curve] and abs(sum(values) - 1) < 1e-10
                         and all(-1e-12 <= value <= 1 + 1e-12 for value in values),
                         f"Invalid aggregate curve grid or state probabilities in {member}.")
                points[curve] += 1
            _require(min(points.values()) > 0 and len(set(points.values())) == 1,
                     f"Missing or different curve grids in {member}.")


def _check_json(value, member):
    if isinstance(value, dict):
        for key, child in value.items():
            field = _field_name(key)
            _require(field not in IDENTIFIERS and not (field in {"companies", "firms"} and type(child) is not int),
                     f"Sensitive identifier or company listing in {member}: {key!r}.")
            _require(field != "example" or child == CASE,
                     f"Unexpected example identifier in {member}.")
            _check_json(child, member)
    elif isinstance(value, list):
        for child in value:
            _check_json(child, member)


def _check_public(path, member):
    suffix = path.suffix.casefold()
    _require(path.stem.casefold() not in PRIVATE_STEMS,
             f"Possible company-level or private export at {member}.")
    if suffix in {".csv", ".tsv"}:
        _check_table(path, member)
    elif suffix == ".json":
        value = _json(path)
        _require(member != CASE_JSON or (isinstance(value, dict) and value.get("example") == CASE),
                 f"The aggregate example is missing its registered label at {member}.")
        _check_json(value, member)
    elif suffix in LOG_SUFFIXES or "logs" in member.parts:
        text = path.read_text(encoding="utf-8", errors="replace")
        _require(not TRACE_IDENTIFIER.search(text), f"A concrete company or row identifier appears in {member}.")
        for line in text.splitlines():
            if re.fullmatch(r"[\w\s,]+", line):
                fields = {_field_name(token) for token in re.split(r"[,\s]+", line)}
                _require(len(fields & IDENTIFIERS) < 2 or not {"code", "rowid", "companyid", "firmid"} & fields,
                         f"Possible company-level table in {member}.")
        return "Traceback (most recent call last):" in text
    return False


def _copy_public(source, destination, staged_repo, copies, tracebacks):
    paths = _files(source) if source.is_dir() else (source,)
    for path in paths:
        member = destination / path.relative_to(source) if source.is_dir() else destination
        suffix = path.suffix.casefold()
        if suffix not in PUBLIC_SUFFIXES and not (member.is_relative_to(REVISION_MEMBER_DIR) and suffix == ".py"):
            continue
        _require(path.is_file() and not path.is_symlink(), f"Unexpected linked public file: {path}.")
        _require(member not in copies, f"Multiple public sources would publish to {member}.")
        target = staged_repo / member
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        if _check_public(target, member):
            tracebacks.append(member.as_posix())
        copies[member] = target


def _source_files(repo, include_context=False):
    sources = {}
    names = (*SOURCES, CONTEXT_SOURCE.name) if include_context else SOURCES
    for directory in names:
        root = repo / "research" / directory
        files = {
            path.relative_to(repo): path for path in _files(root)
            if path.suffix.casefold() in SOURCE_SUFFIXES or path.name in SOURCE_NAMES
        }
        _require(bool(files), f"Missing source files in {root}.")
        for member, path in files.items():
            if path.suffix.casefold() == ".json":
                _check_public(path, member)
        sources.update(files)
    _require(Path("research/er_action/reproduce.sh") in sources, "The reproduction entrypoint is missing.")
    if include_context:
        _require(CONTEXT_SOURCE / "reproduce.sh" in sources, "The E06 reproduction entrypoint is missing.")
    return sources


def _source_member(raw_path, sources):
    member = Path(raw_path)
    relative_to_action = Path("research/er_action") / member
    if relative_to_action in sources:
        member = relative_to_action
    _require(member in sources, f"A registered source is absent from the package: {raw_path}.")
    return member


def _registered_files(path, sources):
    if not path.is_file():
        return {}
    records = _json(path)["files"]
    files = {_source_member(record["path"], sources): record["sha256"] for record in records}
    _require(bool(records) and len(files) == len(records), f"Missing or repeated sources in {path.name}.")
    return files


def _check_source_freezes(root, sources, lock_sha):
    audit = root / "audit"
    development = _registered_files(audit / "development_source_freeze.json", sources)
    evaluation = _registered_files(audit / "evaluation_source_freeze.json", sources)
    extension = _registered_files(audit / "diagnostic_extension.json", sources)
    revisions = []
    for path in audit.glob("evaluation_source_revision_*.json"):
        match = re.fullmatch(r"evaluation_source_revision_(\d+)\.json", path.name)
        _require(match is not None, f"Unrecognized evaluation revision receipt: {path.name}.")
        revisions.append((int(match[1]), path))
    _require(not (revisions or extension) or bool(evaluation), "The evaluation source freeze is missing.")
    _require(not set(extension) & set(evaluation), "A diagnostic extension changes a frozen evaluation source.")
    for _, path in sorted(revisions):
        revision = _json(path)
        _require(revision.get("model_lock_sha256") == lock_sha
                 and revision.get("development_sources_unchanged") is True
                 and revision.get("thresholds_unchanged") is True,
                 f"The evaluation revision is not tied to the unchanged locked experiment: {path.name}.")
        changed = revision["changed_files"]
        members = [_source_member(record["path"], sources) for record in changed]
        _require(bool(changed) and len(members) == len(set(members)), f"Empty or repeated changes in {path.name}.")
        for member, item in zip(members, changed):
            _require(member not in development and evaluation.get(member) == item["before_sha256"],
                     f"Evaluation revision does not continue the recorded hash chain for {member}.")
            evaluation[member] = item["after_sha256"]
        if "old_evaluator_archive" in revision:
            old = Path(revision["old_evaluator_archive"])
            evaluator = [item["before_sha256"] for member, item in zip(members, changed) if member.name == "evaluate.py"]
            _require(old.is_relative_to(REVISION_ARCHIVES) and ".." not in old.parts
                     and old.suffix.casefold() == ".py" and (root / old).is_file() and not (root / old).is_symlink()
                     and len(evaluator) == 1 and _digest(root / old) == evaluator[0],
                     f"The archived evaluator does not match its pre-revision hash in {path.name}.")
    for versions in (development, evaluation, extension):
        for member, sha in versions.items():
            _require(_digest(sources[member]) == sha, f"Packaged source differs from its verified version: {member}.")
    return dict(development_sources=len(development), evaluation_sources=len(evaluation),
                recorded_evaluation_revisions=len(revisions), diagnostic_extensions=len(extension))


def _check_context_sources(context, main, sources, main_lock_sha):
    audit = context / "audit"
    lock = _json(audit / "selection_locked.json")
    protocol = sources[CONTEXT_SOURCE / "protocol.json"]
    bridge_protocol = sources[CONTEXT_SOURCE / "bridge_protocol.json"]
    registration_path, bridge_path = audit / "registered_protocol.json", audit / "bridge_registration.json"
    registration, bridge = _json(registration_path), _json(bridge_path)
    comparison_sha = _digest(main / "compare/paired_comparisons.csv")
    _require(registration.get("protocol_sha256") == lock["protocol_sha256"] == _digest(protocol)
             and registration.get("protocol") == _json(protocol)
             and registration.get("main_comparison_sha256") == lock["main_comparison_sha256"] == comparison_sha
             and registration.get("main_results_already_viewed") is True
             and registration.get("context_data_computation_not_started") is True
             and registration.get("main_model_lock_sha256") == main_lock_sha
             and _digest(registration_path) == lock["registered_protocol_sha256"],
             "The published E06 protocol differs from its locked registration or immutable main comparison.")
    _require(bridge.get("protocol") == _json(bridge_protocol)
             and bridge.get("source_sha256") == lock["bridge_protocol_sha256"] == _digest(bridge_protocol)
             and bridge.get("parent_registration_sha256") == _digest(registration_path)
             and bridge.get("main_model_lock_sha256") == main_lock_sha
             and bridge.get("context_data_computation_not_started") is True
             and _digest(bridge_path) == lock["bridge_registration_sha256"],
             "The published E06 bridge differs from its locked registration.")
    counts = {}
    for phase in ("cache", "development"):
        receipt = audit / f"{phase}_source_freeze.json"
        resolved = _registered_files(receipt, sources)
        _require(protocol in [sources[member] for member in resolved]
                 and bridge_protocol in [sources[member] for member in resolved],
                 f"The E06 {phase} freeze does not cover both protocols.")
        for member, sha in resolved.items():
            _require(_digest(sources[member]) == sha, f"Packaged E06 {phase} source differs: {member}.")
        counts[f"{phase}_sources"] = len(resolved)
    _require(_digest(audit / "development_source_freeze.json") == lock["development_source_freeze_sha256"],
             "The E06 development-source freeze differs from its lock.")
    return counts


def _bundle(staged_delivery, files, lock_sha, failed_jobs, tracebacks, source_checks):
    manifest = []
    for member, source in sorted(files.items()):
        _require(not member.is_absolute() and ".." not in member.parts
                 and not SKIP_DIRS.intersection(part.casefold() for part in member.parts)
                 and member.suffix.casefold() not in PRIVATE_SUFFIXES,
                 f"Restricted ZIP member: {member}.")
        manifest.append(dict(path=member.as_posix(), bytes=source.stat().st_size, sha256=_digest(source)))

    manifest_path = staged_delivery / MANIFEST_NAME
    _write_json(manifest_path, dict(selection_lock_sha256=lock_sha, files=manifest))
    target = staged_delivery / ZIP_NAME
    with ZipFile(target, "x", compression=ZIP_DEFLATED, compresslevel=9) as zip_file:
        for member, source in sorted(files.items()):
            zip_file.write(source, member.as_posix())
        zip_file.write(manifest_path, MANIFEST_NAME)
    with ZipFile(target) as zip_file:
        expected_entries = {record["path"] for record in manifest} | {MANIFEST_NAME}
        names = zip_file.namelist()
        _require(len(names) == len(expected_entries) and set(names) == expected_entries
                 and zip_file.testzip() is None, "The ZIP member list or CRC check failed.")
        for record in manifest:
            with zip_file.open(record["path"]) as stream:
                _require(hashlib.file_digest(stream, "sha256").hexdigest() == record["sha256"],
                         f"Packaged SHA-256 differs for {record['path']}.")
        _require(zip_file.read(MANIFEST_NAME) == manifest_path.read_bytes(), "The archived manifest differs.")

    archive_sha, manifest_sha = _digest(target), _digest(manifest_path)
    (staged_delivery / "SHA256SUMS.txt").write_text(
        f"{archive_sha}  {ZIP_NAME}\n{manifest_sha}  {MANIFEST_NAME}\n", encoding="ascii",
    )
    audit = dict(status="passed", archive=ZIP_NAME, archive_sha256=archive_sha, archive_bytes=target.stat().st_size,
                 manifest_sha256=manifest_sha, archive_members=len(names), member_hashes_verified=True,
                 selection_lock_sha256=lock_sha, retained_failed_job_receipts=sorted(failed_jobs),
                 retained_traceback_logs=sorted(tracebacks), source_checks=source_checks)
    _write_json(staged_delivery / "bundle_verification.json", audit)
    return audit


def _publish(staged, destinations):
    reserved, committed = [], []
    try:
        for target in destinations:
            target.mkdir(exist_ok=False)
            reserved.append(target)
        for target in destinations:
            source = staged / "research" / target.name
            source.rename(target)
            committed.append(target)
    except OSError:
        for target in reversed(committed):
            target.rename(staged / "research" / target.name)
        for target in reversed(reserved):
            if target.exists():
                target.rmdir()
        raise


def _public_entries(root, result_root, compare_root, *, nested_comparison=False):
    compare = compare_root / "compare" if nested_comparison else compare_root
    entries = [(root / "compare", compare), (root / "audit", compare_root / "audit")]
    for year in YEARS:
        for folder in (Path(f"year_{year}"), Path(f"cache/year_{year}")):
            for section in ("audit", "results"):
                source = root / folder / section
                _require(source.is_dir(), f"Required audited results directory is missing: {source}.")
                entries.append((source, result_root / folder / section))
    for name in ("logs", "examples", "analysis", "execution_report"):
        source = root / name
        if source.exists() or source.is_symlink():
            entries.append((source, compare_root / name))
    for source in sorted(root.glob("execution_report.*")) + sorted(root.glob("execution_report_*")):
        entries.append((source, compare_root / source.name))
    return entries


def run(root, repo):
    """Copy audited public outputs and bundle sources without modifying the run."""
    root, repo = Path(root).resolve(), Path(repo).resolve()
    research = repo / "research"
    _require(research.is_dir() and not research.is_symlink(), f"Invalid source repository: {repo}.")
    targets = [research / name for name in OUTPUTS]
    for target in targets:
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
    lock_sha, failed_jobs = _verify_audits(root)
    context = root / CONTEXT_NAME
    _require(not context.is_symlink(), "The E06 exploration root cannot be a symbolic link.")
    has_context = context.exists()
    files = _source_files(repo, include_context=has_context)
    source_checks = _check_source_freezes(root, files, lock_sha)
    result_root, compare_root, delivery_root = (Path("research") / target.name for target in targets)
    entries = _public_entries(root, result_root, compare_root)
    if has_context:
        context_sha, context_failed = _verify_audits(context, main_lock_sha=lock_sha)
        source_checks["E06"] = {**_check_context_sources(context, root, files, lock_sha), "selection_lock_sha256": context_sha}
        failed_jobs.extend(f"{CONTEXT_NAME}/{name}" for name in context_failed)
        entries.extend(_public_entries(context, result_root / CONTEXT_NAME, compare_root / CONTEXT_NAME,
                                       nested_comparison=True))

    with TemporaryDirectory(prefix=".stage-er-action-public-", dir=research) as temporary:
        staged = Path(temporary)
        copies, tracebacks = {}, []
        for source, destination in entries:
            _copy_public(source, destination, staged, copies, tracebacks)
        delivery = staged / delivery_root
        delivery.mkdir(parents=True)
        _require((staged / compare_root).is_dir() and (staged / result_root).is_dir(),
                 "The publication staging missed comparison or annual results.")
        audit = _bundle(delivery, {**files, **copies}, lock_sha, failed_jobs, tracebacks, source_checks)
        _publish(staged, targets)
    print(f"PUBLIC BUNDLE PASSED {ZIP_NAME} {audit['archive_sha256']}", flush=True)
    return audit


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run", type=Path, required=True, help="Completed private run root")
    cli.add_argument("--repo", type=Path, required=True, help="Repository for the three new public directories")
    args = cli.parse_args()
    run(args.run, args.repo)
