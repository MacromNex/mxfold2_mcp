#!/usr/bin/env python3
"""Regression test for BUG-D: pretrained-parameter resolution.

Old code did `from mxfold2 import default_conf`, a symbol that does not exist in
mxfold2 0.1.2, so the failure was reported as "cannot import name 'default_conf'"
and the neural models silently ran without trained weights. The lookup must now
resolve mxfold2's bundled TrainSetAB.pth and either load it or say explicitly
that it is incompatible (never a misleading import error).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "env_py37" / "bin" / "python3"
SCRIPT = ROOT / "scripts" / "rna_structure_prediction.py"


def main() -> int:
    failures = []

    resolve = ("import sys; sys.path.insert(0, 'scripts');"
               "from lib.utils import find_pretrained_params as f; print(f())")
    r = subprocess.run([str(PY), "-c", resolve], capture_output=True, text=True, cwd=str(ROOT))
    path = Path(r.stdout.strip())
    if r.returncode != 0 or not path.exists():
        failures.append(f"find_pretrained_params did not resolve: rc={r.returncode} out={r.stdout!r} err={r.stderr[-200:]!r}")

    r2 = subprocess.run(
        [str(PY), str(SCRIPT), "--input", str(ROOT / "examples" / "data" / "test_short.fa"),
         "--output", "/tmp/_pretrained_regression.json", "--model", "Mix", "--verbose"],
        capture_output=True, text=True, cwd=str(ROOT))
    out = r2.stdout + r2.stderr
    if r2.returncode != 0:
        failures.append(f"Mix prediction rc={r2.returncode}")
    if "default_conf" in out:
        failures.append("still references the non-existent mxfold2.default_conf")
    if "Loaded pre-trained" not in out and "incompatible" not in out and "not found" not in out:
        failures.append("no explicit pretrained-parameter message")

    for f in failures:
        print("FAIL:", f)
    print("pretrained-params regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
