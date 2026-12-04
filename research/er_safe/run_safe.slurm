#!/bin/bash
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=2
#SBATCH --mem=7G
#SBATCH --time=08:00:00
#SBATCH --output=logs/safe_%x_%j.log
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=${PY:-/home/lemon/miniforge3/bin/python}
: "${V1_ROOT:?}" "${SAFE_RUN:?}"
case "${1:?year or compare}" in
  2023|2024|2025) "$PY" -B research/er_safe/run.py fit --v1-root "$V1_ROOT" --output "$SAFE_RUN/year_$1" --year "$1" ;;
  compare) "$PY" -B research/er_safe/compare.py --run "$SAFE_RUN" ;;
  *) echo 'unknown action';exit 2 ;;
esac
