#!/usr/bin/env bash
#SBATCH --partition=compute
#SBATCH --nodelist=lemon
#SBATCH --cpus-per-task=2
#SBATCH --mem=6G
#SBATCH --time=04:00:00
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
lemon_python=/home/lemon/LLMworkspace/fdrsf_er_protected_increment_v1_20261205/venv/bin/python
python=${PYTHON:-${PY:-$lemon_python}}
if [[ -n ${SLURM_JOB_ID:-} ]]; then
    cd -- "${SLURM_SUBMIT_DIR:?Submit from the project repository}"
    launcher=research/er_action_context/execute_stage.py
else
    here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
    launcher=$here/execute_stage.py
fi
exec "$python" -B "$launcher" "$@"
