#!/bin/bash
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=2
#SBATCH --mem=5G
#SBATCH --time=02:00:00
#SBATCH --output=logs/curve_%x_%j.log
set -euo pipefail
bash research/er_curve/reproduce.sh finish --run "${CURVE_RUN:?}"
