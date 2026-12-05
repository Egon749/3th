#!/usr/bin/env bash
# Run the frozen action experiment in a fresh output directory.
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1

usage() {
    cat <<'HELP'
Usage: reproduce.sh OUTPUT V1_ROOT CURVE_RUN PROTECTED_RUN [PYTHON]
       OUTPUT=... V1_ROOT=... CURVE_RUN=... PROTECTED_RUN=... PYTHON=... reproduce.sh

OUTPUT must be a new directory outside the frozen inputs. PYTHON may be
an interpreter path or command. By default use the existing Lemon protected
venv when present, or python3. Stage logs and receipts are kept under OUTPUT.
HELP
}

fail() {
    printf '%s\n' "$*" >&2
    exit 2
}

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    usage
    exit 0
fi
case $# in
    0)
        output=${OUTPUT:-}
        v1_root=${V1_ROOT:-}
        curve_run=${CURVE_RUN:-}
        protected_run=${PROTECTED_RUN:-}
        python=${PYTHON:-}
        ;;
    4|5)
        output=$1
        v1_root=$2
        curve_run=$3
        protected_run=$4
        python=${5:-${PYTHON:-}}
        ;;
    *)
        usage >&2
        exit 2
        ;;
esac
[[ -n "$output" && -n "$v1_root" && -n "$curve_run" && -n "$protected_run" ]] ||
    fail "Supply OUTPUT, V1_ROOT, CURVE_RUN and PROTECTED_RUN. See --help."
[[ ! -e "$output" && ! -L "$output" ]] || fail "OUTPUT already exists: $output"

output=$(realpath -m -- "$output")
[[ ! -e "$output" && ! -L "$output" ]] || fail "OUTPUT already exists: $output"
for input in "$v1_root" "$curve_run" "$protected_run"; do
    [[ -d "$input" ]] || fail "Frozen input directory does not exist: $input"
    resolved=$(realpath -- "$input")
    [[ "$output" != "$resolved" && "$output" != "${resolved%/}/"* ]] ||
        fail "OUTPUT must be outside the frozen input directory: $input"
done

lemon_python=/home/lemon/LLMworkspace/fdrsf_er_protected_increment_v1_20261205/venv/bin/python
if [[ -z "$python" ]]; then
    if [[ -x "$lemon_python" ]]; then
        python=$lemon_python
    else
        python=python3
    fi
fi
command -v -- "$python" >/dev/null || fail "Python interpreter not found: $python"

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
stage_args=(--run "$output" --v1-root "$v1_root" --curve-run "$curve_run" --protected-run "$protected_run")
years=(2023 2024 2025)

logged() {
    local log=$1
    shift
    printf 'Log %s\n' "$log"
    if "$@" 2>&1 | tee -- "$log"; then
        return 0
    else
        local statuses=("${PIPESTATUS[@]}")
        printf 'Stage failed. Log retained at %s\n' "$log" >&2
        if (( statuses[0] != 0 )); then
            return "${statuses[0]}"
        fi
        return "${statuses[1]}"
    fi
}

run_stage() {
    local stage=$1
    local label=$stage
    shift
    if [[ $# -gt 0 ]]; then
        label="${label}_$1"
        set -- --year "$1"
    fi
    logged "$output/logs/local_${label}.log" \
        "$python" -B "$here/execute_stage.py" "$stage" "${stage_args[@]}" "$@"
}

# initialize creates OUTPUT itself, so start with a separate log and move it on success.
init_log=$(mktemp "${TMPDIR:-/tmp}/fd-rsf-action-initialize.XXXXXXXX.log")
logged "$init_log" "$python" -B "$here/execute_stage.py" initialize "${stage_args[@]}"
mv -- "$init_log" "$output/logs/local_initialize.log"

for year in "${years[@]}"; do
    run_stage cache "$year"
done

logged "$output/logs/local_development_source_freeze.log" "$python" -B - "$here" "$output" <<'PY'
from datetime import datetime, timezone
from hashlib import file_digest
from pathlib import Path
import json
import platform
import sys

here, output = (Path(arg).resolve() for arg in sys.argv[1:])
research = here.parent
repo = research.parent
sources = [here, *(research / name for name in ("er_curve", "er_protected", "er_safe", "code", "vendor"))]
excluded = {"__pycache__", ".git", ".venv", "private"}
types = {".py", ".json", ".sh", ".slurm", ".txt"}
files = sorted({
    path
    for source in sources
    for path in source.rglob("*")
    if path.suffix in types and path.is_file()
    and not excluded.intersection(path.relative_to(repo).parts)
    and not path.is_relative_to(output)
})
records = []
for path in files:
    if not path.resolve().is_relative_to(repo):
        raise ValueError(f"Source file points outside the project: {path.relative_to(repo)}")
    with path.open("rb") as source:
        records.append({
            "path": path.relative_to(repo).as_posix(),
            "sha256": file_digest(source, "sha256").hexdigest(),
        })
record = {
    "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
    "python_version": platform.python_version(),
    "files": records,
}
receipt = output / "audit/development_source_freeze.json"
with receipt.open("x", encoding="utf-8") as stream:
    json.dump(record, stream, indent=2)
    stream.write("\n")
print(f"Frozen source files {len(records)}")
PY

for year in "${years[@]}"; do
    run_stage develop "$year"
done
run_stage lock
for year in "${years[@]}"; do
    run_stage evaluate "$year"
done
for year in "${years[@]}"; do
    run_stage support "$year"
    run_stage rule-states "$year"
done
if [[ -f "$here/case_example.py" ]]; then
    run_stage case-example
fi
run_stage compare
run_stage figures
logged "$output/logs/local_development_analysis.log" "$python" -B "$here/development_analysis.py" --run "$output"
logged "$output/logs/local_support_analysis.log" "$python" -B "$here/support_analysis.py" --run "$output"
run_stage preserve-after
logged "$output/logs/local_context_reproduction.log" bash "$here/../er_action_context/reproduce.sh" \
    "$output/exploratory_context" "$output" "$v1_root" "$curve_run" "$protected_run" "$python"
logged "$output/logs/local_report.log" "$python" -B "$here/report.py" --run "$output"
printf 'Reproduction complete at %s\n' "$output"
