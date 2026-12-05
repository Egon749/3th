#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PY=${PY:-/home/lemon/miniforge3/bin/python}
HERE=$(cd "$(dirname "$0")" && pwd)
mode=${1:?Use selftest, initialize, year, finish or all}; shift
case "$mode" in
  selftest) exec "$PY" -B "$HERE/selftest.py" "$@" ;;
  initialize|year|preserve-after) exec "$PY" -B "$HERE/pipeline.py" "$mode" "$@" ;;
  finish) exec "$PY" -B "$HERE/finish.py" "$@" ;;
  all)
    "$PY" -B "$HERE/pipeline.py" initialize "$@"
    for year in 2023 2024 2025; do "$PY" -B "$HERE/pipeline.py" year "$@" --year "$year"; done
    exec "$PY" -B "$HERE/finish.py" "$@" ;;
  *) exit 2 ;;
esac
