#!/bin/bash
#SBATCH --job-name=fdrsf_native_score
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=02:00:00
#SBATCH --array=0-20%6
#SBATCH --output=logs/score_%A_%a.log
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
methods=(Recent Pooled Fixed Evidence_param B-grid B-native V1_Evidence)
year=$((2023+SLURM_ARRAY_TASK_ID/7))
method=${methods[$((SLURM_ARRAY_TASK_ID%7))]}
/home/lemon/miniforge3/bin/python -B code/score.py "$PWD" "$year" "$method"
