#!/bin/bash
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=2
#SBATCH --mem=6G
#SBATCH --time=04:00:00
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PY=${PY:-/home/lemon/LLMworkspace/fdrsf_er_protected_increment_v1_20261205/venv/bin/python}
exec "$PY" -B research/er_action/execute_stage.py "$@"
