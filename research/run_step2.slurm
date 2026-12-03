#!/bin/bash
#SBATCH --job-name=fdrsf_step2
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=3
#SBATCH --mem=16G
#SBATCH --time=24:00:00
#SBATCH --output=logs/step2_%x_%j.log
# Step 2. Run from research/. One variant per job, then the comparison:
#   j1=$(sbatch --parsable -J s2_leaf   run_step2.slurm leaf)
#   j2=$(sbatch --parsable -J s2_shift  run_step2.slurm shift)
#   j3=$(sbatch --parsable -J s2_season run_step2.slurm season)
#   sbatch -J s2_compare --dependency=afterok:$j1:$j2:$j3 run_step2.slurm compare
# ALLG_RUN: completed step-1 all_global run; FROZEN_RUN: frozen first-landmark run; V1_ROOT: frozen inputs.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=${PY:-/home/lemon/miniforge3/bin/python}
V1=${V1_ROOT:-private/input_v1}
ALLG=${ALLG_RUN:-allweeks_all_global}
FROZEN=${FROZEN_RUN:-validation_full}
test -f "$ALLG/private/scores_2024_Recent.parquet" || { echo "all_global run not found: $ALLG"; exit 1; }
case "${1:?variant: leaf|shift|season|compare}" in
  leaf)   $PY -B run_comparison.py --mode full --v1-root "$V1" --output step2_leaf   --workers 3 --sampling all_global --evidence leaf ;;
  shift)  $PY -B run_comparison.py --mode full --v1-root "$V1" --output step2_shift  --workers 3 --sampling all_global --evidence shift_leaf ;;
  season) $PY -B run_comparison.py --mode full --v1-root "$V1" --output step2_season --workers 3 --sampling all_global --season calendar ;;
  compare)
    $PY -B code/solver_selftest.py step2_selftest
    $PY -B code/regression_check.py --v1-root "$V1" --frozen-run "$FROZEN" --allg-run "$ALLG" --work step2_regression --step2-root .
    $PY -B code/phase_report.py --run allg="$ALLG" --run leaf=step2_leaf --run shift=step2_shift --run season=step2_season --output step2_compare \
      --compare leaf:Evidence_param=allg:Recent --compare leaf:Evidence_param=allg:Pooled \
      --compare shift:Pooled=allg:Pooled --compare shift:Evidence_param=allg:Recent --compare shift:Evidence_param=leaf:Evidence_param \
      --compare season:Pooled=allg:Pooled --compare season:Recent=allg:Recent --compare season:Evidence_param=allg:Evidence_param ;;
  *) echo "unknown variant $1"; exit 2 ;;
esac
