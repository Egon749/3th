#!/bin/bash
#SBATCH --job-name=fdrsf_step3
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=3
#SBATCH --mem=16G
#SBATCH --time=24:00:00
#SBATCH --output=logs/step3_%x_%j.log
# Step 3. Run from research/. One variant per job, then the comparison (see README_ZH.md, 第 3 步).
#   for v in exact_both exact_recovery exact_mix shift_exact_mix shift_exact_recovery; do sbatch -J s3_$v run_step3.slurm $v; done
#   with delisting types (DELISTING_TYPES=/abs/path.csv): also typed and shift_typed
#   then: sbatch -J s3_compare --dependency=afterok:<all job ids> run_step3.slurm compare
# Needs ALLG_RUN (step-1 all_global), FROZEN_RUN (frozen first-landmark), V1_ROOT, and step2_leaf/shift/season in research/.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PY=${PY:-/home/lemon/miniforge3/bin/python}
V1=${V1_ROOT:-private/input_v1}
ALLG=${ALLG_RUN:-allweeks_all_global}
FROZEN=${FROZEN_RUN:-validation_full}
RUN="$PY -B run_comparison.py --mode full --v1-root $V1 --workers 3 --sampling all_global"
for d in "$ALLG" step2_shift step2_season; do test -f "$d/private/scores_2024_Recent.parquet" || { echo "required run not found: $d"; exit 1; }; done
case "${1:?variant}" in
  exact_both)           $RUN --output step3_exact_both           --season exact --season-causes both ;;
  exact_recovery)       $RUN --output step3_exact_recovery       --season exact --season-causes recovery ;;
  exact_mix)            $RUN --output step3_exact_mix            --season exact --season-causes recovery_mix ;;
  shift_exact_mix)      $RUN --output step3_shift_exact_mix      --season exact --season-causes recovery_mix --evidence shift_leaf ;;
  shift_exact_recovery) $RUN --output step3_shift_exact_recovery --season exact --season-causes recovery --evidence shift_leaf ;;
  typed)                $RUN --output step3_typed                --season exact --season-causes typed --delisting-types "${DELISTING_TYPES:?}" ;;
  shift_typed)          $RUN --output step3_shift_typed          --season exact --season-causes typed --delisting-types "${DELISTING_TYPES:?}" --evidence shift_leaf ;;
  compare)
    $PY -B code/solver_selftest.py step3_selftest
    $PY -B code/regression_check.py --v1-root "$V1" --frozen-run "$FROZEN" --allg-run "$ALLG" --work step3_regression \
      --refit step2_leaf --refit step2_shift --refit step2_season --step2-root . --step3-root .
    RUNS=(--run allg="$ALLG" --run shift=step2_shift --run season=step2_season --run exB=step3_exact_both --run exR=step3_exact_recovery
          --run exM=step3_exact_mix --run sxM=step3_shift_exact_mix --run sxR=step3_shift_exact_recovery)
    PAIRS=(--compare exB:Pooled=season:Pooled --compare exR:Pooled=allg:Pooled --compare exM:Pooled=allg:Pooled --compare exM:Pooled=exB:Pooled
           --compare exR:Recent=allg:Recent --compare exM:Recent=allg:Recent
           --compare sxM:Evidence_param=shift:Evidence_param --compare sxR:Evidence_param=shift:Evidence_param
           --compare sxM:Evidence_param=allg:Recent --compare sxM:Evidence_param=allg:Pooled --compare sxM:Evidence_param=exM:Recent
           --compare sxR:Evidence_param=allg:Recent --compare sxR:Evidence_param=exR:Recent)
    if [ -f step3_typed/private/scores_2024_Recent.parquet ] && [ -f step3_shift_typed/private/scores_2024_Recent.parquet ]; then
      RUNS+=(--run ty=step3_typed --run sty=step3_shift_typed)
      PAIRS+=(--compare ty:Pooled=exM:Pooled --compare ty:Recent=exM:Recent --compare sty:Evidence_param=sxM:Evidence_param --compare sty:Evidence_param=allg:Recent)
    fi
    $PY -B code/phase_report.py "${RUNS[@]}" "${PAIRS[@]}" --output step3_compare_all
    $PY -B code/phase_report.py "${RUNS[@]}" "${PAIRS[@]}" --years 2024 2025 --output step3_compare_2024on ;;
  *) echo "unknown variant $1"; exit 2 ;;
esac
