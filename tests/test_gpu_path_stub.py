#!/usr/bin/env python3
"""L2 fixture E2E for the GPU code path (BUG-AB) without a GPU.

This host has no NVIDIA device (nvidia-smi absent, /dev/nvidia* absent), so real
CUDA execution cannot be exercised. Instead torch.cuda is stubbed to look
available and torch.nn.Module.to is wrapped to record the requested device, so
the branch "gpu>=0 -> move the model to cuda:<id>" really runs and its device
request is asserted.

Residual risk (recorded in the handoff): actual kernel execution on a GPU is
still unverified here.

torch/mxfold2 live in env_py37, so the script re-executes itself there when run
from the main environment.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY37 = ROOT / "env_py37" / "bin" / "python3"


def main() -> int:
    import torch  # only importable under env_py37

    sys.path.insert(0, str(ROOT / "scripts"))
    from rna_structure_prediction import run_rna_structure_prediction

    input_fa = str(ROOT / "examples" / "data" / "test_short.fa")
    failures = []
    moved = []

    real_to = torch.nn.Module.to

    def fake_to(self, *a, **kw):
        device = a[0] if a else kw.get("device")
        if device is not None and str(device).startswith("cuda"):
            moved.append(str(device))
            return self  # do not actually move (no GPU present)
        return real_to(self, *a, **kw)

    torch.nn.Module.to = fake_to
    torch.cuda.is_available = lambda: True
    torch.cuda.device_count = lambda: 1

    # 1) valid GPU id -> model moved to cuda:0, prediction succeeds
    r = run_rna_structure_prediction(input_fa, "/tmp/_gpu_stub.json", model="MixC", gpu=0, verbose=False)
    if r.get("status") != "success":
        failures.append(f"stubbed gpu=0 run failed: {r.get('error')}")
    if moved != ["cuda:0"]:
        failures.append(f"model.to() devices = {moved}, expected ['cuda:0']")

    # 2) out-of-range GPU id -> explicit device-count error
    moved.clear()
    r2 = run_rna_structure_prediction(input_fa, "/tmp/_gpu_stub2.json", model="MixC", gpu=3, verbose=False)
    if r2.get("status") != "error" or "only 1 CUDA device" not in str(r2.get("error")):
        failures.append(f"gpu=3 did not give the device-count error: {r2}")

    for f in failures:
        print("FAIL:", f)
    print("gpu path (stub) regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        import torch  # noqa: F401
    except ImportError:
        if not PY37.exists():
            print("SKIP: env_py37 not present")
            sys.exit(0)
        sys.exit(subprocess.call([str(PY37), str(Path(__file__).resolve())]))
    sys.exit(main())
