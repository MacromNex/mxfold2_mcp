#!/usr/bin/env python3
"""Regression tests for the examples' --output contracts.

BUG-AY: use_case_1's documented --output (a directory for per-sequence BPSEQ
files) failed with "No such file or directory: '<dir>/<id>.bpseq'" because
mxfold2 does not create the directory.

BUG-AZ: use_case_4's --output claims "Output directory for trained model", but
demo mode never trains anything, so the directory was left empty while the run
reported success. It now writes an explicit training_summary.json.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY37 = ROOT / "env_py37" / "bin" / "python3"


def run(script, *args):
    return subprocess.run([str(PY37), str(ROOT / "examples" / script), *args],
                          capture_output=True, text=True, cwd=str(ROOT))


def main() -> int:
    if not PY37.exists():
        print("SKIP: env_py37 not present")
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="exout_"))
    failures = []

    # BUG-AY: BPSEQ directory output
    bpseq_dir = tmp / "bpseq"
    r = run("use_case_1_basic_prediction.py", "--input", "examples/data/test_short.fa",
            "--model", "Turner", "--output", str(bpseq_dir))
    if r.returncode != 0:
        failures.append(f"use_case_1 --output rc={r.returncode}: {(r.stdout + r.stderr).strip()[-120:]}")
    files = sorted(p.name for p in bpseq_dir.glob("*.bpseq")) if bpseq_dir.is_dir() else []
    if len(files) != 2:
        failures.append(f"use_case_1 --output produced {files} (expected 2 .bpseq files)")
    else:
        body = (bpseq_dir / files[0]).read_text().splitlines()
        if not body or not body[0].startswith("# ") or "\t" not in body[1]:
            failures.append(f"BPSEQ content looks wrong: {body[:2]}")

    # BUG-AZ: training output must not be an empty directory claiming a model
    out_dir = tmp / "trained"
    r = run("use_case_4_model_training.py", "--dataset", str(tmp / "ds"),
            "--model", "Mix", "--epochs", "1", "--output", str(out_dir))
    if r.returncode != 0:
        failures.append(f"use_case_4 --output rc={r.returncode}")
    summary = out_dir / "training_summary.json"
    if not summary.exists():
        failures.append("use_case_4 --output left no training_summary.json (empty dir)")
    else:
        data = json.loads(summary.read_text())
        if not (data.get("demo_mode") and data.get("simulated")):
            failures.append(f"training_summary.json does not flag the simulation: {data}")

    for f in failures:
        print("FAIL:", f)
    print("example --output contracts:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
