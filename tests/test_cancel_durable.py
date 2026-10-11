#!/usr/bin/env python3
"""Regression test for BUG-AU: a successful cancel must stay cancelled.

cancel_job writes status=cancelled, but the worker thread used to overwrite it
with failed/completed once the killed process was reaped - in a 25-iteration
stress run the cancellation was lost 25/25 times, and it made the MCP matrix's
cancel assertion flaky.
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
    tmp = Path(tempfile.mkdtemp(prefix="cancel_"))
    slow = tmp / "slow.py"
    slow.write_text("import time\ntime.sleep(2)\n", encoding="utf-8")

    successes = 0
    for i in range(5):
        jm = JobManager(jobs_dir=tmp / f"jobs{i}")
        jid = jm.submit_job(script_path=str(slow), args={}, job_name=f"c{i}")["job_id"]
        time.sleep(0.3)  # let the worker start
        res = jm.cancel_job(jid)
        if res.get("status") != "success":
            continue  # it finished before we could cancel; not a failure
        successes += 1
        # let the worker thread settle, then confirm the status survived
        time.sleep(0.5)
        st = jm.get_job_status(jid)["status"]
        if st != "cancelled":
            failures.append(f"iteration {i}: cancel succeeded but final status={st!r}")
        # BUG-AV: concurrent writers used to share one "<name>.tmp", so
        # os.replace() raised FileNotFoundError and the metadata could be left
        # unwritten; it must always remain readable JSON.
        try:
            meta = jm._load_metadata(jid)
            if not meta or meta.get("status") != "cancelled":
                failures.append(f"iteration {i}: metadata after cancel = {meta}")
        except Exception as e:  # noqa: BLE001
            failures.append(f"iteration {i}: metadata unreadable after the race: {e!r}")

    if successes == 0:
        failures.append("cancel never reported success - test could not exercise the path")

    for f in failures:
        print("FAIL:", f)
    print(f"cancel durability regression: {'PASS' if not failures else 'FAIL'} "
          f"({successes} successful cancels)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
