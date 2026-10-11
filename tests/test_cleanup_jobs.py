#!/usr/bin/env python3
"""Regression tests for scripts/cleanup_jobs.py (BUG-BA).

The tool exists to delete old job directories *safely*, yet no test touched it:
making its delete loop a no-op was caught by 0 tests. Covered here:
  * dry run by default - nothing is removed;
  * --delete alone is still a dry run (both --delete and --apply are required);
  * --archive --delete --apply removes only whitelisted, old job directories and
    writes an archive + manifest naming what was deleted.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "cleanup_jobs.py"


def make_jobs_dir():
    d = Path(tempfile.mkdtemp(prefix="cleanup_"))
    jobs = d / "jobs"
    old = jobs / "aaaaaaaa"        # 8 hex, stale  -> target
    fresh = jobs / "bbbbbbbb"      # 8 hex, fresh  -> kept
    notjob = jobs / "notajob"      # not an id      -> kept
    for p in (old, fresh, notjob):
        p.mkdir(parents=True)
    stamp = time.time() - 10 * 86400
    os.utime(old, (stamp, stamp))
    return d, jobs, old, fresh, notjob


def run(jobs, *extra):
    return subprocess.run([sys.executable, str(SCRIPT), "--jobs-dir", str(jobs), "--days", "7", *extra],
                          capture_output=True, text=True, cwd=str(ROOT))


def main() -> int:
    failures = []
    d, jobs, old, fresh, notjob = make_jobs_dir()

    r = run(jobs)                      # dry run
    if r.returncode != 0 or not old.exists():
        failures.append("dry run removed something or failed")
    if "Would delete" not in r.stdout:
        failures.append(f"dry run did not announce its plan: {r.stdout.strip()[:80]!r}")

    r = run(jobs, "--delete")          # still dry without --apply
    if not old.exists():
        failures.append("--delete without --apply deleted a directory")

    manifest = d / "manifest.json"
    r = run(jobs, "--archive", "--delete", "--apply", "--manifest", str(manifest))
    if r.returncode != 0:
        failures.append(f"apply run rc={r.returncode}: {r.stderr[-120:]}")
    if old.exists():
        failures.append("--archive --delete --apply did not remove the stale job dir")
    if not fresh.exists() or not notjob.exists():
        failures.append("apply removed a directory that was not a target")
    if not manifest.exists():
        failures.append("manifest was not written")
    else:
        data = json.loads(manifest.read_text())
        if data.get("deleted") != ["aaaaaaaa"]:
            failures.append(f"manifest deleted={data.get('deleted')!r}, expected ['aaaaaaaa']")
        archived = Path(data["archived"]) if data.get("archived") else None
        if not archived or not archived.exists():
            failures.append("manifest does not point at an existing archive")
        else:
            import tarfile
            with tarfile.open(archived, "r:gz") as tf:
                members = tf.getnames()
            if not any("aaaaaaaa" in m for m in members):
                failures.append(f"archive is empty of the deleted job: {members}")

    for f in failures:
        print("FAIL:", f)
    print("cleanup_jobs regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
