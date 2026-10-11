#!/usr/bin/env python3
"""Regression test for BUG-AE: --output is a file, not a directory.

README Example 4 used to run
  rna_structure_prediction.py --input "$f" --output results/batch/
With a directory path the script wrote a *regular file* named ``results/batch``
and every loop iteration overwrote it, silently discarding all but the last
input. The three output-producing scripts now reject a directory-like --output.

Contract asserted:
  * --output results/foo/     -> non-zero exit, explicit "not a directory" error
  * --output results/foo.json -> exit 0 and the file exists
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY37 = ROOT / "env_py37" / "bin" / "python3"
INPUT = ROOT / "examples" / "data" / "test_short.fa"

SCRIPTS = {
    "rna_structure_prediction.py": ["--model", "Turner"],
    "thermodynamic_analysis.py": ["--detailed"],
    "model_comparison.py": ["--models", "Turner"],
}


def run(script, output, *extra):
    return subprocess.run(
        [str(PY37), str(ROOT / "scripts" / script), "--input", str(INPUT),
         "--output", output, *extra],
        capture_output=True, text=True, cwd=str(ROOT),
    )


def main() -> int:
    if not PY37.exists():
        print("SKIP: env_py37 not present")
        return 0

    failures = []
    tmp = Path(tempfile.mkdtemp(prefix="outguard_"))
    for script, extra in SCRIPTS.items():
        bad = run(script, str(tmp) + "/", *extra)
        combined = bad.stdout + bad.stderr
        if bad.returncode == 0:
            failures.append(f"{script}: directory --output exited 0")
        if "not a directory" not in combined:
            failures.append(f"{script}: no clear directory error ({combined.strip()[-90:]!r})")

        good_path = tmp / (script.replace(".py", "") + ".json")
        good = run(script, str(good_path), *extra)
        if good.returncode != 0:
            failures.append(f"{script}: valid file --output failed rc={good.returncode}")
        elif not good_path.exists():
            failures.append(f"{script}: valid file --output produced nothing")

    for f in failures:
        print("FAIL:", f)
    print("output path guard regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
