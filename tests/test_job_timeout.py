#!/usr/bin/env python3
"""Regression test for BUG-AJ: background jobs must not run forever.

INSTALLATION.md advertised a "Job timeout" knob that did not exist: the manager
waited on the child process with no limit, so a hung script left the job in
`running` forever. JobManager now enforces a wall-clock limit (default
DEFAULT_TIMEOUT, overridable with MXFOLD2_JOB_TIMEOUT, 0 disables) and marks the
job failed with "Job timed out after Ns".
"""
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from jobs.manager import JobManager  # noqa: E402


def main() -> int:
    failures = []
    tmp = Path(tempfile.mkdtemp(prefix="jobtimeout_"))
    hung = tmp / "hang.py"
    hung.write_text("import time\nwhile True:\n    time.sleep(1)\n", encoding="utf-8")

    jm = JobManager(jobs_dir=tmp / "jobs", timeout=3)
    submitted = jm.submit_job(script_path=str(hung), args={}, job_name="hang")
    job_id = submitted["job_id"]

    status = "pending"
    error = ""
    for _ in range(40):  # <= 20s, well past the 3s limit
        st = jm.get_job_status(job_id)
        status = st.get("status")
        error = st.get("error") or ""
        if status in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.5)

    if status != "failed":
        failures.append(f"hung job status={status!r}, expected 'failed'")
    if "timed out" not in error:
        failures.append(f"error does not mention the timeout: {error!r}")
    if jm._running_jobs:
        failures.append(f"child process still tracked: {jm._running_jobs}")

    # 0 disables the limit (constructor contract)
    if JobManager(jobs_dir=tmp / "jobs2", timeout=0).timeout != 0:
        failures.append("timeout=0 was not preserved (should disable the limit)")

    for f in failures:
        print("FAIL:", f)
    print("job timeout regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
