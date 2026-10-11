#!/usr/bin/env python3
"""Regression test for BUG-D: neural models must use the trained weights.

mxfold2 ships TrainSetAB.conf (architecture) + TrainSetAB.pth (weights). They
belong to model 'MixC'. Older code either imported a non-existent
`mxfold2.default_conf` symbol or built the net from the scripts' own defaults
(num_filters=None -> 96), so the checkpoint never matched and every neural
prediction silently ran with untrained weights.

Contract asserted here:
  * 'MixC' loads the architecture from TrainSetAB.conf and loads the weights
    strictly (no shape mismatch);
  * 'Mix' is told, explicitly, that the bundled checkpoint targets 'MixC';
  * 'Turner' is unaffected (regex-free: it prints no pretrained message).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / "env_py37" / "bin" / "python3"
SCRIPT = ROOT / "scripts" / "rna_structure_prediction.py"
INPUT = ROOT / "examples" / "data" / "test_short.fa"


def run(model: str):
    return subprocess.run(
        [str(PY), str(SCRIPT), "--input", str(INPUT),
         "--output", f"/tmp/_pretrained_{model}.json", "--model", model, "--verbose"],
        capture_output=True, text=True, cwd=str(ROOT),
    )


def main() -> int:
    failures = []

    mixc = run("MixC")
    out = mixc.stdout + mixc.stderr
    if mixc.returncode != 0:
        failures.append(f"MixC rc={mixc.returncode}")
    if "architecture loaded from TrainSetAB.conf" not in out:
        failures.append("MixC did not pick up the bundled architecture")
    if "Loaded pre-trained parameters" not in out:
        failures.append("MixC did not load the trained weights")
    if "did not match" in out:
        failures.append("MixC weights still mismatch the model")

    mix = run("Mix")
    out2 = mix.stdout + mix.stderr
    if mix.returncode != 0:
        failures.append(f"Mix rc={mix.returncode}")
    if "target model 'MixC'" not in out2:
        failures.append("Mix did not report that the checkpoint targets MixC")

    turner = run("Turner")
    out3 = turner.stdout + turner.stderr
    if turner.returncode != 0:
        failures.append(f"Turner rc={turner.returncode}")
    if "pre-trained parameters" in out3:
        failures.append("Turner should not attempt a neural checkpoint load")

    for f in failures:
        print("FAIL:", f)
    print("pretrained-params regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
