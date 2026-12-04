#!/bin/bash
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=08:00:00
#SBATCH --output=logs/curve_%x_%j.log
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PY=${PY:-/home/lemon/miniforge3/bin/python}
: "${V1_ROOT:?}" "${PREVIOUS_SAFE:?}" "${CURVE_RUN:?}"
exec "$PY" -B research/er_curve/run.py context --v1-root "$V1_ROOT" --previous "$PREVIOUS_SAFE" --run "$CURVE_RUN" --year "$1" --fold "$2"
