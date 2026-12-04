#!/bin/bash
set -euo pipefail
: "${SYM_RUN:?new absolute output directory}" "${V1_ROOT:?}" "${PREVIOUS_ER:?}" "${ALLG_RUN:?}" "${SXR_RUN:?}"
export PY=${PY:-/home/lemon/miniforge3/bin/python}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
if [ -e "$SYM_RUN" ]; then echo 'SYM_RUN must not exist' >&2; exit 1; fi
mkdir -p "$SYM_RUN/private" "$SYM_RUN/config" "$SYM_RUN/audit" logs
cp research/er_symmetric/protocol.json "$SYM_RUN/config/protocol.json"
"$PY" -B research/er_symmetric/preserve.py --run "$SYM_RUN" --previous "$PREVIOUS_ER" --stage before
"$PY" -B research/er_symmetric/run.py selftest --output "$SYM_RUN/audit/selftest.json"
"$PY" -B - <<'PY'
import os,json,hashlib
from pathlib import Path
r=Path(os.environ['SYM_RUN']);p=Path('research/er_symmetric');j={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in p.iterdir() if f.is_file()};(r/'audit/code_before_fit.json').write_text(json.dumps(j,indent=2))
PY
ids=()
for year in 2023 2024 2025; do ids+=("$(sbatch --parsable -J "SYM_$year" research/er_symmetric/run_er.slurm "$year")"); done
dependency=$(IFS=:; echo "${ids[*]}")
sbatch --parsable -J SYM_compare --dependency="afterok:$dependency" research/er_symmetric/run_er.slurm compare
printf '%s\n' "${ids[@]}" > "$SYM_RUN/audit/fit_job_ids.txt"
# After completion:
# "$PY" -B research/er_symmetric/audit_run.py --run "$SYM_RUN" --v1-root "$V1_ROOT"
# "$PY" -B research/er_symmetric/preserve.py --run "$SYM_RUN" --previous "$PREVIOUS_ER" --stage after
