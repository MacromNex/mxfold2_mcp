#!/usr/bin/env python3
"""Safely clean old background-job directories (BUG-K).

Safety model (R13 / A21):
  * dry-run by default - prints what would be removed, deletes nothing;
  * deletion requires BOTH --delete and --apply;
  * only directories directly under <jobs-dir> whose name is an 8-hex job id
    AND whose mtime is older than --days are considered (explicit whitelist);
  * --archive writes a tar.gz of the selected jobs before deleting, and every
    action is recorded in a JSON manifest.
"""
import argparse
import json
import re
import shutil
import sys
import tarfile
import time
from pathlib import Path

JOB_ID_RE = re.compile(r"^[0-9a-f]{8}$")
ROOT = Path(__file__).resolve().parent.parent


def select_jobs(jobs_dir: Path, days: int):
    cutoff = time.time() - days * 86400
    targets = []
    if not jobs_dir.is_dir():
        return targets
    for p in sorted(jobs_dir.iterdir()):
        if p.is_dir() and JOB_ID_RE.match(p.name) and p.stat().st_mtime < cutoff:
            targets.append(p)
    return targets


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs-dir", default=str(ROOT / "jobs"), help="jobs root (default: <repo>/jobs)")
    ap.add_argument("--days", type=int, default=7, help="only jobs older than this many days")
    ap.add_argument("--delete", action="store_true", help="required to delete anything")
    ap.add_argument("--apply", action="store_true", help="required to delete anything")
    ap.add_argument("--archive", action="store_true", help="tar.gz selected jobs before deleting")
    ap.add_argument("--manifest", default=None, help="path to write the JSON action record")
    args = ap.parse_args()

    jobs_dir = Path(args.jobs_dir)
    targets = select_jobs(jobs_dir, args.days)
    if not targets:
        print("No matching job directories (id-pattern and older than {0} day(s)) under {1}.".format(args.days, jobs_dir))
        return 0

    will_delete = args.delete and args.apply
    print("{0} {1} job dir(s) under {2}:".format("Deleting" if will_delete else "Would delete", len(targets), jobs_dir))
    for t in targets:
        print("  -", t.name)

    if not will_delete:
        print("\nDry run only. Re-run with --delete --apply to remove them (add --archive to save a tarball first).")
        return 0

    entry = {"jobs_dir": str(jobs_dir), "days": args.days, "deleted": [], "archived": None}
    if args.archive:
        archive = jobs_dir / "jobs-archive-{0}.tar.gz".format(time.strftime("%Y%m%d-%H%M%S"))
        with tarfile.open(archive, "w:gz") as tf:
            for t in targets:
                tf.add(t, arcname=t.name)
        entry["archived"] = str(archive)
        print("archived ->", archive)

    for t in targets:
        shutil.rmtree(t)
        entry["deleted"].append(t.name)

    if args.manifest:
        mp = Path(args.manifest)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps(entry, indent=2))
        print("manifest ->", mp)

    print("Deleted {0} job dir(s).".format(len(entry["deleted"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
