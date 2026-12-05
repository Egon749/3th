#!/bin/bash
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
PY=${PY:-python}
export PY
if [[ "${1:-}" == selftest ]]; then
  shift
  exec bash "$HERE/../er_protected/reproduce.sh" selftest "$@"
fi
bash "$HERE/../er_protected/reproduce.sh" all "$@"
run_dir=""
while [[ $# -gt 0 ]]; do
  if [[ "$1" == --run ]]; then run_dir="$2"; shift 2; else shift; fi
done
"$PY" "$HERE/summarize.py" --compare "$run_dir/compare"
