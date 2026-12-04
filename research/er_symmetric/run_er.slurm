#!/bin/bash
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=2
#SBATCH --mem=10G
#SBATCH --time=08:00:00
#SBATCH --output=logs/sym_%x_%j.log
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=${PY:-/home/lemon/miniforge3/bin/python}
: "${V1_ROOT:?}" "${SYM_RUN:?}"
case "${1:?year or compare}" in
  2023|2024|2025) "$PY" -B research/er_symmetric/run.py fit --v1-root "$V1_ROOT" --output "$SYM_RUN/year_$1" --year "$1" ;;
  compare) "$PY" -B research/er_symmetric/compare.py --run "$SYM_RUN" --previous "$PREVIOUS_ER" --allg "$ALLG_RUN" --sxr "$SXR_RUN" ;;
  *) echo 'unknown action';exit 2 ;;
esac
