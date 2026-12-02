#!/bin/bash
#SBATCH --job-name=fdrsf_full_replay
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=3
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=logs/full_%j.log
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
/home/lemon/miniforge3/bin/python -B run_comparison.py --mode full --v1-root private/input_v1 --output validation_full --workers 3
