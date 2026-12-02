#!/bin/bash
#SBATCH --job-name=fdrsf_param_fit
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=1
#SBATCH --mem=3G
#SBATCH --time=01:00:00
#SBATCH --array=0-2%3
#SBATCH --output=logs/fit_%A_%a.log
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
/home/lemon/miniforge3/bin/python -B code/fit_leaves.py "$PWD" "$((2023+SLURM_ARRAY_TASK_ID))"
