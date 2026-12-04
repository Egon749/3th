#!/bin/bash
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=2
#SBATCH --mem=6G
#SBATCH --time=02:00:00
#SBATCH --output=logs/safe_%x_%j.log
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=${PY:-/home/lemon/miniforge3/bin/python}
: "${V1_ROOT:?}" "${SAFE_RUN:?}" "${PREVIOUS_SYMMETRIC:?}"
"$PY" -B research/er_safe/audit.py --run "$SAFE_RUN" --v1-root "$V1_ROOT"
"$PY" -B research/er_safe/compare.py --run "$SAFE_RUN"
"$PY" -B research/er_safe/preserve.py --run "$SAFE_RUN" --previous "$PREVIOUS_SYMMETRIC" --stage after
