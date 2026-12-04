#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PY=${PY:-/home/lemon/miniforge3/bin/python}
HERE=$(cd "$(dirname "$0")" && pwd)
exec "$PY" -B "$HERE/reproduce.py" "$@"
