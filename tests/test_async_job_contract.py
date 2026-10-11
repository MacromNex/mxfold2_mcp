#!/usr/bin/env python3
"""Regression test for BUG-C: the async (submit_*) job contract.

The job manager used to spawn `["python", script_path]`, which inherited the
MCP server's own interpreter (./env, Python 3.10, no mxfold2). Every submitted
job therefore died with "MXfold2 not available". Jobs must instead run under
the legacy environment that actually has mxfold2/torch.

Runs with the main env (./env); the job itself must succeed via env_py37.
"""
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from jobs.manager import JobManager  # noqa: E402


def main() -> int:
    jobs_dir = Path(tempfile.mkdtemp(prefix="mxfold2_jobs_"))
    jm = JobManager(jobs_dir=jobs_dir)

    submitted = jm.submit_job(
        script_path=str(ROOT / "scripts" / "rna_structure_prediction.py"),
        args={"input": str(ROOT / "examples" / "data" / "test_short.fa"),
              "model": "Turner", "gpu": -1, "verbose": True},
        job_name="regression_async",
    )
    job_id = submitted["job_id"]

    deadline = time.time() + 120
    status = "pending"
    while time.time() < deadline:
        status = jm.get_job_status(job_id)["status"]
        if status in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.5)

    failures = []
    if status != "completed":
        log = jm.get_job_log(job_id, tail=50)
        failures.append(f"job status={status}, expected completed; log={log.get('log_lines')}")

    result = jm.get_job_result(job_id)
    if result.get("status") != "success":
        failures.append(f"get_job_result={result}")
    else:
        inner = result.get("result", {})
        preds = inner.get("predictions") if isinstance(inner, dict) else None
        if not preds:
            failures.append(f"no predictions in result: {str(inner)[:200]}")

    log = jm.get_job_log(job_id, tail=20)
    lines = log.get("log_lines") or []
    if log.get("status") != "success" or log.get("total_lines", 0) < 1 or not lines:
        failures.append(f"job log empty/invalid: {log}")
    elif not any("MXfold2" in ln or "Success" in ln for ln in lines):
        failures.append(f"job log does not contain the script output: {lines[:3]}")

    for f in failures:
        print("FAIL:", f)
    print("async job contract regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
