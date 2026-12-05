#!/usr/bin/env bash
# Reproduce the E06 exploration beneath an already completed main run.
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1

usage() {
    printf '%s\n' 'Usage: reproduce.sh CONTEXT MAIN V1_ROOT CURVE_RUN PROTECTED_RUN [PYTHON]' \
        'CONTEXT must be a new or empty directory directly beneath MAIN. MAIN must be compared and preserved.'
}

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    usage
    exit 0
fi
if [[ $# -lt 5 || $# -gt 6 ]]; then
    usage >&2
    exit 2
fi
context=$1
main_run=$2
v1=$3
curve=$4
protected=$5
lemon_python=/home/lemon/LLMworkspace/fdrsf_er_protected_increment_v1_20261205/venv/bin/python
python=${6:-${PYTHON:-}}
if [[ -z "$python" ]]; then
    if [[ -x "$lemon_python" ]]; then
        python=$lemon_python
    else
        python=python3
    fi
fi
command -v -- "$python" >/dev/null
if [[ -L "$context" ]] || [[ -e "$context" && ! -d "$context" ]]; then
    printf 'Invalid CONTEXT path %s\n' "$context" >&2
    exit 2
fi
context=$(realpath -m -- "$context")
main_run=$(realpath -- "$main_run")
if [[ $(dirname -- "$context") != "$main_run" ]]; then
    printf 'CONTEXT must be directly beneath MAIN.\n' >&2
    exit 2
fi
if [[ -d "$context" && -n $(find "$context" -mindepth 1 -maxdepth 1 -print -quit) ]]; then
    printf 'CONTEXT must be empty. Existing context artifacts remain at %s\n' "$context" >&2
    exit 2
fi

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
stage_args=(--run "$context" --main-run "$main_run" --v1-root "$v1" --curve-run "$curve" --protected-run "$protected")
years=(2023 2024 2025)

logged() {
    local log=$1
    shift
    printf 'Log %s\n' "$log"
    if "$@" 2>&1 | tee -- "$log"; then
        return 0
    else
        local statuses=("${PIPESTATUS[@]}")
        printf 'E06 stage failed. Log retained at %s\n' "$log" >&2
        if (( statuses[0] != 0 )); then
            return "${statuses[0]}"
        fi
        return "${statuses[1]}"
    fi
}

run_stage() {
    local stage=$1 label=$1
    shift
    if [[ $# -gt 0 ]]; then
        label="${label}_$1"
        set -- --year "$1"
    fi
    logged "$context/logs/local_${label}.log" \
        "$python" -B "$here/execute_stage.py" "$stage" "${stage_args[@]}" "$@"
}

init_log=$(mktemp "${TMPDIR:-/tmp}/fd-rsf-e06-initialize.XXXXXXXX.log")
logged "$init_log" "$python" -B "$here/execute_stage.py" initialize "${stage_args[@]}"
mv -- "$init_log" "$context/logs/local_initialize.log"
for year in "${years[@]}"; do
    run_stage cache "$year"
done
run_stage freeze-development
for year in "${years[@]}"; do
    run_stage develop "$year"
done
run_stage lock
for year in "${years[@]}"; do
    run_stage evaluate "$year"
done
run_stage compare
printf 'E06 reproduction complete at %s\n' "$context"
