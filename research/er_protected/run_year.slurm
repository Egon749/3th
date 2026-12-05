#!/bin/bash
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=2
#SBATCH --mem=6G
#SBATCH --time=02:00:00
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec bash research/er_protected/reproduce.sh year --run "$NEW_RUN" --previous "$PREVIOUS_RUN" --v1-root "$V1_ROOT" --year "$1"
