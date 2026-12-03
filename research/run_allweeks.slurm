#!/bin/bash
#SBATCH --job-name=fdrsf_allweeks
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=3
#SBATCH --mem=12G
#SBATCH --time=06:00:00
#SBATCH --output=logs/allweeks_%j.log
# Step 1 of the sampling check: refit leaves on all in-bag weeks (company weighted), score, then
# compare with the frozen first-landmark run by annual-report phase. Run from research/.
# FROZEN_RUN must be a completed frozen full run (default: validation_full); V1_ROOT the frozen inputs.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=/home/lemon/miniforge3/bin/python
V1=${V1_ROOT:-private/input_v1}
FROZEN=${FROZEN_RUN:-validation_full}
test -f "$FROZEN/private/scores_2024_Recent.parquet" || { echo "Frozen run not found: $FROZEN"; exit 1; }
for s in all_global all_leaf; do
  $PY -B run_comparison.py --mode full --v1-root "$V1" --output "allweeks_${s}" --workers 3 --sampling "$s"
done
$PY -B code/phase_report.py --run first="$FROZEN" --run allg=allweeks_all_global --run allleaf=allweeks_all_leaf --output phase_compare
