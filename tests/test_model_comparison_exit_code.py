#!/usr/bin/env python3
"""Regression test for BUG-A (model_comparison.py).

Guards two contracts:
  1. a run where at least one model succeeds reports success and exits 0;
  2. a run where every model fails must NOT print a success headline and must
     exit non-zero (R17: exit code is a machine contract; the aggregator must
     distinguish "ran to completion" from "succeeded").

Requires the legacy MXfold2 environment (env_py37); the script under test
imports mxfold2/torch, which are only installed there.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "env_py37" / "bin" / "python3"
SCRIPT = ROOT / "scripts" / "model_comparison.py"
INPUT = ROOT / "examples" / "data" / "test_short.fa"


def run(models: str, out: str):
    return subprocess.run(
        [str(PY), str(SCRIPT), "--input", str(INPUT), "--models", models,
         "--output", out, "--verbose"],
        capture_output=True, text=True, cwd=str(ROOT),
    )


def main() -> int:
    failures = []

    # 1. positive path: Turner+Mix must both succeed.
    ok = run("Turner,Mix", "/tmp/_mc_regression_ok.csv")
    if ok.returncode != 0:
        failures.append(f"positive run returned {ok.returncode}, expected 0")
    if "2/2 models" not in ok.stdout:
        failures.append("positive run did not report '2/2 models'")
    if "unsupported format string" in (ok.stdout + ok.stderr):
        failures.append("positive run still hits the formatter crash")

    # 2. bad input path: an unsupported model must exit non-zero.
    bad = run("Bogus", "/tmp/_mc_regression_bad.csv")
    if bad.returncode == 0:
        failures.append("bad-model run exited 0, expected non-zero")
    if "✅" in bad.stdout and "Success" in bad.stdout:
        failures.append("bad-model run printed a success headline")

    for f in failures:
        print("FAIL:", f)
    print("model_comparison exit-code regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
