"""Run the registered E06 stages against a completed main run."""

from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import file_digest
from importlib import import_module
import json
import os
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
REPO = RESEARCH.parent
MAIN_SOURCE = RESEARCH / "er_action"
PACKAGE = "research.er_action_context"
YEARS = (2023, 2024, 2025)
ANNUAL_STAGES = ("cache", "develop", "evaluate")
STAGES = ("initialize", "cache", "freeze-development", "develop", "lock", "evaluate", "compare")
REGISTRATION = "registered_protocol.json"
BRIDGE_REGISTRATION = "bridge_registration.json"
CACHE_FREEZE = "cache_source_freeze.json"
DEVELOPMENT_FREEZE = "development_source_freeze.json"
MAIN_CODE = (
    "gates.py", "select_gates.py", "data_adapter.py", "evaluate.py", "compare.py",
    "protocol.json", "experiment_registry.json",
)
DEVELOPMENT_CODE = (
    "driver.py", "execute_stage.py", "run_stage.slurm", "reproduce.sh",
    "select_context.py", "context_compare.py",
)
CONTEXT_LOCK_ARCHIVES = ("model", "bootstrap_choices", "bootstrap_method_names", "development_scores")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, record):
    """Publish a complete receipt without replacing an existing artifact."""
    with TemporaryDirectory(prefix=".context-receipt-", dir=path.parent) as folder:
        staged = Path(folder) / path.name
        staged.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.link(staged, path)


def _main_anchors(main_run):
    lock_path = main_run / "audit/selection_locked.json"
    lock_hash = digest(lock_path)
    lock = read_json(lock_path)
    compared = read_json(main_run / "compare/comparison_check.json")
    preserved = read_json(main_run / "audit/preservation_after.json")
    require(
        lock["status"] == "locked" and set(lock["years"]) == set(map(str, YEARS))
        and compared["status"] == "passed" and compared["selection_lock_sha256"] == lock_hash
        and compared["all_year_evaluations_passed"]
        and preserved["status"] == "passed" and preserved["unchanged"] is True,
        "E06 requires the completed, compared, and preserved main run.",
    )
    return {
        "main_model_lock_sha256": lock_hash,
        "main_comparison_sha256": digest(main_run / "compare/paired_comparisons.csv"),
    }


def _registration_fields(main_run):
    path = HERE / "protocol.json"
    protocol = read_json(path)
    require(
        protocol["experiment_id"] == "E06" and tuple(protocol["years"]) == YEARS
        and protocol["status"] == "exploratory_after_main_results"
        and protocol["no_primary_replacement"] is True,
        "Unexpected E06 protocol.",
    )
    return {
        "protocol": protocol,
        "protocol_sha256": digest(path),
        **_main_anchors(main_run),
        "main_results_already_viewed": True,
        "context_data_computation_not_started": True,
    }


def _bridge_fields(registration_file, registered):
    path = HERE / "bridge_protocol.json"
    bridge = read_json(path)
    require(
        bridge["experiment_id"] == registered["protocol"]["experiment_id"]
        and bridge["no_new_external_selection"] is True,
        "Unexpected E06 bridge protocol.",
    )
    return {
        "protocol": bridge,
        "source_sha256": digest(path),
        "main_model_lock_sha256": registered["main_model_lock_sha256"],
        "context_data_computation_not_started": True,
        "parent_registration_sha256": digest(registration_file),
    }


def _verify_record(path, expected):
    record = read_json(path)
    registered_at = datetime.fromisoformat(record["registered_at_utc"])
    require(
        registered_at.tzinfo is not None and registered_at <= datetime.now(timezone.utc)
        and all(record.get(key) == value for key, value in expected.items()),
        f"Registered E06 inputs differ from {path.name}.",
    )
    return registered_at


def _verify_registrations(context, main_run):
    primary = context / "audit" / REGISTRATION
    bridge = context / "audit" / BRIDGE_REGISTRATION
    expected = _registration_fields(main_run)
    registered_at = _verify_record(primary, expected)
    bridge_at = _verify_record(bridge, _bridge_fields(primary, expected))
    require(registered_at <= bridge_at, "The E06 bridge predates its parent registration.")
    return {
        "registered_protocol_sha256": digest(primary),
        "bridge_registration_sha256": digest(bridge),
        "main_model_lock_sha256": expected["main_model_lock_sha256"],
    }


def _imported_sources():
    frozen = {MAIN_SOURCE / name for name in MAIN_CODE}
    for name in ("er_curve", "er_safe", "er_protected", "code", "vendor"):
        for path in (RESEARCH / name).rglob("*"):
            if path.suffix in {".py", ".json"} and path.is_file() and "private" not in path.parts:
                frozen.add(path)
    return frozen


def _source_paths(development):
    paths = _imported_sources() | {HERE / name for name in ("cache.py", "protocol.json", "bridge_protocol.json")}
    if development:
        paths.update(HERE / name for name in DEVELOPMENT_CODE)
    return paths


def _read_source_freeze(context, name, development):
    path = context / "audit" / name
    frozen = read_json(path)
    paths = set()
    for file in frozen["files"]:
        location = (REPO / file["path"]).resolve()
        require(
            location.is_relative_to(REPO) and digest(location) == file["sha256"],
            f"Frozen E06 source changed: {file['path']}.",
        )
        paths.add(location)
    required = _source_paths(development)
    require(required <= paths, f"E06 source freeze {name} is incomplete.")
    return frozen


def _freeze_source(context, name, development):
    path = context / "audit" / name
    if path.is_file():
        _read_source_freeze(context, name, development)
        return
    files = []
    for location in sorted(_source_paths(development)):
        require(location.resolve().is_relative_to(REPO), "E06 source points outside the project.")
        files.append({"path": location.relative_to(REPO).as_posix(), "sha256": digest(location)})
    write_json(path, {
        "frozen_at_utc": stamp(),
        "python_version": platform.python_version(),
        "experiment_id": "E06",
        "files": files,
    })
    print(f"E06_SOURCE_FREEZE {name} {len(files)} files", flush=True)


def initialize(context, main_run):
    expected = _registration_fields(main_run)
    context.mkdir(mode=0o700, exist_ok=True)
    require(
        {path.name for path in context.iterdir()} <= {"audit", "cache", "logs", "private"},
        "E06 initialization requires a new or registration-only context directory.",
    )
    for folder in ("audit", "cache", "logs", "private"):
        path = context / folder
        path.mkdir(mode=0o700, exist_ok=True)
        require(not path.is_symlink(), f"E06 output directory {folder} is a symbolic link.")
    require(
        not any((context / "cache").iterdir()) and not any((context / "private").iterdir()),
        "E06 caches or private outputs already exist.",
    )
    audit = context / "audit"
    require(
        {path.name for path in audit.iterdir()} <= {REGISTRATION, BRIDGE_REGISTRATION, CACHE_FREEZE, "jobs"},
        "E06 initialization found later stage receipts.",
    )
    primary = audit / REGISTRATION
    bridge = audit / BRIDGE_REGISTRATION
    if not primary.is_file():
        require(not bridge.exists(), "The E06 bridge registration has no parent registration.")
        write_json(primary, {"registered_at_utc": stamp(), **expected})
    _verify_record(primary, expected)
    if not bridge.is_file():
        write_json(bridge, {"registered_at_utc": stamp(), **_bridge_fields(primary, expected)})
    registration = _verify_registrations(context, main_run)
    _freeze_source(context, CACHE_FREEZE, development=False)
    print("E06_INITIALIZED", registration["registered_protocol_sha256"], flush=True)


def freeze_development(context):
    _read_source_freeze(context, CACHE_FREEZE, development=False)
    for year in YEARS:
        cached = read_json(context / f"cache/year_{year}/audit/context_cache.json")
        require(
            cached["status"] == "passed" and cached["year"] == year and not cached["test_labels_opened"],
            f"E06 {year} cache lacks a passing development-only receipt.",
        )
    _freeze_source(context, DEVELOPMENT_FREEZE, development=True)


def _verify_all_years_locked(context, registration):
    lock = read_json(context / "audit/selection_locked.json")
    require(
        lock["status"] == "locked" and set(lock["years"]) == set(map(str, YEARS))
        and lock["all_years_locked_before_outer_scoring"] is True
        and all(lock[key] == value for key, value in registration.items()),
        "E06 outer scoring requires all years and both registrations to be locked.",
    )
    for year in YEARS:
        annual = context / f"year_{year}"
        frozen = lock["years"][str(year)]
        require(
            digest(annual / "audit/selection_locked.json") == frozen["annual_lock_sha256"]
            and all(
                digest(annual / f"private/{name}.npz") == frozen[f"{name}_sha256"]
                for name in CONTEXT_LOCK_ARCHIVES
            ),
            f"E06 {year} model or bootstrap choices differ from the all-year lock.",
        )


def parse_args(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument("--run", "--context-root", dest="run", type=Path, required=True)
    parser.add_argument("--main-run", type=Path, required=True)
    parser.add_argument("--v1-root", type=Path, required=True)
    parser.add_argument("--curve-run", type=Path, required=True)
    parser.add_argument("--protected-run", type=Path, required=True)
    parser.add_argument("--year", type=int, choices=YEARS)
    args = parser.parse_args(argv)
    if (args.stage in ANNUAL_STAGES) != (args.year is not None):
        parser.error("--year is required for cache, develop and evaluate, and is omitted for other stages.")
    return args


def run_stage(args):
    main_run = args.main_run.resolve()
    require(not args.run.is_symlink(), "E06 context root is a symbolic link.")
    context = args.run.resolve()
    v1, curve, protected = (path.resolve() for path in (args.v1_root, args.curve_run, args.protected_run))
    require(context.parent == main_run, "E06 context output must be a direct child of the main run.")
    require(
        all(path.is_dir() and not context.is_relative_to(path) for path in (v1, curve, protected)),
        "E06 needs the three frozen input directories and a separate output directory.",
    )
    stage, year = args.stage, args.year
    if stage == "initialize":
        return initialize(context, main_run)
    registration = _verify_registrations(context, main_run)
    if stage == "freeze-development":
        return freeze_development(context)

    sys.path.insert(0, str(REPO))
    if stage == "cache":
        _read_source_freeze(context, CACHE_FREEZE, development=False)
        build = import_module(f"{PACKAGE}.cache").build_year
        result = build(main_run, curve, v1, context / f"cache/year_{year}", year)
        _read_source_freeze(context, CACHE_FREEZE, development=False)
    else:
        _read_source_freeze(context, DEVELOPMENT_FREEZE, development=True)
        if stage == "develop":
            result = import_module(f"{PACKAGE}.select_context").develop(context, year)
        elif stage == "lock":
            result = import_module(f"{PACKAGE}.select_context").lock_all(context)
        elif stage == "evaluate":
            _verify_all_years_locked(context, registration)
            evaluate = import_module("research.er_action.evaluate").evaluate_year
            result = evaluate(v1, curve, protected, context / f"cache/year_{year}", context / f"year_{year}", year)
        else:
            _verify_all_years_locked(context, registration)
            result = import_module(f"{PACKAGE}.context_compare").run(main_run, context)
        _read_source_freeze(context, DEVELOPMENT_FREEZE, development=True)
    require(registration == _verify_registrations(context, main_run), "E06 registration changed during a stage.")
    return result


if __name__ == "__main__":
    os.umask(0o077)
    run_stage(parse_args())
