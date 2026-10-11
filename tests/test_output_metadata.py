#!/usr/bin/env python3
"""Regression test for BUG-AH: the written JSON must match README Example 1.

README Example 1 promises an output "JSON file with structure predictions in
dot-bracket notation, MFE energies for each sequence, processing metadata and
timing information". The file used to carry only the in-memory config as
`metadata` - no timing, no input, no sequence count.

Asserts the on-disk artifact, not the in-memory return value.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY37 = ROOT / "env_py37" / "bin" / "python3"
SCRIPT = ROOT / "scripts" / "rna_structure_prediction.py"
INPUT = ROOT / "examples" / "data" / "test_short.fa"


def main() -> int:
    if not PY37.exists():
        print("SKIP: env_py37 not present")
        return 0

    out = Path(tempfile.mkdtemp(prefix="meta_")) / "prediction.json"
    proc = subprocess.run(
        [str(PY37), str(SCRIPT), "--input", str(INPUT), "--output", str(out),
         "--model", "Turner"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    failures = []
    if proc.returncode != 0:
        failures.append(f"run rc={proc.returncode}: {proc.stderr[-120:]}")
    elif not out.exists():
        failures.append("no output file produced")
    else:
        data = json.loads(out.read_text())
        preds = data.get("predictions") or []
        meta = data.get("metadata") or {}
        if not preds:
            failures.append("no predictions in the artifact")
        else:
            first = preds[0]
            for key in ("sequence_id", "sequence", "structure", "score", "length"):
                if key not in first:
                    failures.append(f"prediction missing `{key}`")
            if any(c not in first["structure"] for c in "()."):
                failures.append("structure is not dot-bracket notation")
        for key in ("processing_time", "num_sequences", "input_file"):
            if key not in meta:
                failures.append(f"metadata missing `{key}` (README Example 1 promise)")
        if not isinstance(meta.get("processing_time"), (int, float)):
            failures.append("processing_time is not numeric")

    for f in failures:
        print("FAIL:", f)
    print("output metadata regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
