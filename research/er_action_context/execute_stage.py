"""Execute one E06 stage and record its actual Slurm or local outcome."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic

if __package__:
    from .driver import parse_args, write_json
else:
    from driver import parse_args, write_json


def main(argv):
    args = parse_args(argv)
    begin = datetime.now(timezone.utc)
    tick = monotonic()
    job_id = os.environ.get("SLURM_JOB_ID", f"local_{os.getpid()}")
    retry = os.environ.get("SLURM_RESTART_COUNT", "0")
    outcome = subprocess.run(
        [sys.executable, "-B", str(Path(__file__).with_name("driver.py")), *argv],
        check=False,
    )
    year = args.year if args.year is not None else "all"
    record = {
        "stage": args.stage,
        "year": year,
        "job_id": job_id,
        "slurm_restart_count": retry,
        "start_utc": begin.isoformat(),
        "end_utc": datetime.now(timezone.utc).isoformat(),
        "seconds": monotonic() - tick,
        "exit_code": outcome.returncode,
        "status": "passed" if outcome.returncode == 0 else "failed",
    }
    # Always retain a receipt in scheduler stdout, including a failure before initialization.
    print(json.dumps(record, ensure_ascii=False), flush=True)
    root = args.run.resolve()
    audit = root / "audit"
    if (
        audit.is_dir() and not audit.is_symlink() and not args.run.is_symlink()
        and root.parent == args.main_run.resolve() and not (audit / "jobs").is_symlink()
    ):
        folder = audit / "jobs"
        folder.mkdir(exist_ok=True, mode=0o700)
        attempt = f"_{retry}" if retry != "0" else ""
        write_json(folder / f"{args.stage}_{year}_{job_id}{attempt}.json", record)
    return outcome.returncode if outcome.returncode >= 0 else 128 - outcome.returncode


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main(sys.argv[1:]))
