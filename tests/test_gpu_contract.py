#!/usr/bin/env python3
"""Regression test for BUG-AB: --gpu must be honoured or refused.

The prediction scripts printed "Device: GPU" and exited 0 on a CPU-only host
because they never touched torch.cuda - the --gpu flag was a no-op that also
misreported the device. Requesting a GPU without CUDA must now fail loudly
(R17: exit code is a machine contract).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "env_py37" / "bin" / "python3"
SCRIPT = ROOT / "scripts" / "rna_structure_prediction.py"
INPUT = ROOT / "examples" / "data" / "test_short.fa"


def run(*extra):
    return subprocess.run(
        [str(PY), str(SCRIPT), "--input", str(INPUT), "--output", "/tmp/_gpu_regression.json",
         "--model", "MixC", *extra],
        capture_output=True, text=True, cwd=str(ROOT),
    )


def cuda_available() -> bool:
    r = subprocess.run([str(PY), "-c", "import torch; print(torch.cuda.is_available())"],
                       capture_output=True, text=True)
    return r.stdout.strip() == "True"


def main() -> int:
    failures = []
    cpu = run()
    if cpu.returncode != 0:
        failures.append(f"default (CPU) run rc={cpu.returncode}")
    if "Device: CPU" not in cpu.stdout:
        failures.append("default run did not report Device: CPU")

    if not cuda_available():
        gpu = run("--gpu", "0")
        out = gpu.stdout + gpu.stderr
        if gpu.returncode == 0:
            failures.append("--gpu 0 exited 0 on a CPU-only host")
        if "CUDA is not available" not in out:
            failures.append(f"--gpu 0 did not report the missing CUDA runtime: {out[-120:]!r}")
        if "Device: GPU" in gpu.stdout:
            failures.append("--gpu 0 still claims Device: GPU without running on a GPU")
    else:
        print("note: CUDA present, skipping the no-CUDA assertion")

    for f in failures:
        print("FAIL:", f)
    print("gpu contract regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
