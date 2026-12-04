#!/bin/bash
# Run from repository root; all outputs go to a NEW directory.
set -euo pipefail
: "${ER_RUN:?set a new absolute output directory}" "${V1_ROOT:?}" "${ALLG_RUN:?}" "${SXR_RUN:?}"
PY=${PY:-/home/lemon/miniforge3/bin/python}
export PY OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
if [ -e "$ER_RUN" ]; then echo 'ER_RUN must not exist' >&2; exit 1; fi
mkdir -p "$ER_RUN/private" "$ER_RUN/config" "$ER_RUN/audit" logs
cp research/er_network/protocol.json "$ER_RUN/config/protocol.json"
"$PY" -B research/er_network/preserve.py --run "$ER_RUN" --stage before
"$PY" -B research/er_network/run.py selftest --output "$ER_RUN/audit/selftest.json"
ids=()
for year in 2023 2024 2025; do
  ids+=("$(sbatch --parsable -J "ER_$year" research/er_network/run_er.slurm "$year")")
done
dependency=$(IFS=:; echo "${ids[*]}")
sbatch --parsable -J ER_compare --dependency="afterok:$dependency" research/er_network/run_er.slurm compare
printf '%s\n' "${ids[@]}" > "$ER_RUN/audit/fit_job_ids.txt"
# After the comparison completes, verify frozen input hashes with:
# "$PY" -B research/er_network/preserve.py --run "$ER_RUN" --stage after
