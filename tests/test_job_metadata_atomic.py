#!/usr/bin/env python3
"""Regression test for BUG-O: torn reads of job metadata.

JobManager._save_metadata used a plain open(...,'w') + json.dump, so a reader
that hit the file mid-write raised json.JSONDecodeError. Metadata writes must
be atomic (write to a temp file, then os.replace).
"""
import json
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from jobs.manager import JobManager  # noqa: E402


def two_writer_race() -> list:
    """BUG-AV: two writers must not share one "<name>.tmp" file.

    _save_metadata is called directly (the callers' lock is not in play), so a
    shared temp name makes os.replace() blow up with FileNotFoundError.
    """
    problems = []
    jobs_dir = Path(tempfile.mkdtemp(prefix="mxfold2_meta2_"))
    jm = JobManager(jobs_dir=jobs_dir)
    job_id = "twowriters"
    (jobs_dir / job_id).mkdir(parents=True, exist_ok=True)

    stop = threading.Event()

    def writer(tag):
        i = 0
        while not stop.is_set() and i < 4000:
            try:
                jm._save_metadata(job_id, {"job_id": job_id, "writer": tag, "status": "running", "n": i})
            except Exception as e:  # noqa: BLE001
                problems.append(f"{tag} writer raised {type(e).__name__}: {e}")
                return
            i += 1

    threads = [threading.Thread(target=writer, args=(t,), daemon=True) for t in ("A", "B")]
    for t in threads:
        t.start()
    while any(t.is_alive() for t in threads):
        try:
            meta = jm._load_metadata(job_id)
            if meta is not None and not isinstance(meta, dict):
                problems.append(f"metadata is not a dict: {meta!r}")
        except Exception as e:  # noqa: BLE001
            problems.append(f"reader raised {type(e).__name__}: {e}")
            break
    stop.set()
    for t in threads:
        t.join(timeout=5)
    return problems


def main() -> int:
    jobs_dir = Path(tempfile.mkdtemp(prefix="mxfold2_meta_"))
    jm = JobManager(jobs_dir=jobs_dir)
    job_id = "racetest"
    (jobs_dir / job_id).mkdir(parents=True, exist_ok=True)

    stop = threading.Event()
    errors = []

    def writer():
        i = 0
        while not stop.is_set() and i < 3000:
            jm._save_metadata(job_id, {"job_id": job_id, "status": "running", "n": i})
            i += 1

    t = threading.Thread(target=writer, daemon=True)
    t.start()

    reads = 0
    while t.is_alive():
        try:
            meta = jm._load_metadata(job_id)
            if meta is not None:
                reads += 1
        except json.JSONDecodeError as e:
            errors.append(str(e))
            break
        except Exception as e:  # noqa: BLE001
            errors.append(f"{type(e).__name__}: {e}")
            break

    stop.set()
    t.join(timeout=5)

    errors += two_writer_race()

    for e in errors:
        print("FAIL:", e)
    print(f"reads={reads}")
    print("job metadata atomicity regression:", "PASS" if not errors else "FAIL")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
