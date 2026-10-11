#!/usr/bin/env python3
"""Every key in the shipped config templates must be honoured by its script.

The templates used to carry nested sections (output / analysis /
model_parameters / comparison_sets / structural_features / training_parameters /
demo_data) that no script read, so editing them silently did nothing (BUG-BF).
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PAIRS = {
    "default_config.json": None,                        # the keys every script honours
    "rna_structure_prediction_config.json": "rna_structure_prediction.py",
    "model_comparison_config.json": "model_comparison.py",
    "thermodynamic_analysis_config.json": "thermodynamic_analysis.py",
    "model_training_demo_config.json": "model_training_demo.py",
}
COMMON = {"gpu", "seed", "verbose"}


def honoured(script_name):
    src = (ROOT / "scripts" / script_name).read_text()
    allowed = set()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "DEFAULT_CONFIG":
            allowed = {k.value for k in node.value.keys if isinstance(k, ast.Constant)}
    allowed |= set(re.findall(r'config\["(\w+)"\]', src))
    allowed |= set(re.findall(r'config\.get\("(\w+)"', src))
    allowed |= set(re.findall(r'overrides\["(\w+)"\]', src))
    return allowed


def main() -> int:
    failures = []
    for cfg_name, script_name in PAIRS.items():
        keys = {k for k in json.loads((ROOT / "configs" / cfg_name).read_text()) if not k.startswith("_")}
        allowed = COMMON if script_name is None else honoured(script_name)
        bad = sorted(keys - allowed)
        if bad:
            failures.append(f"{cfg_name}: keys no script honours: {bad}")
    for f in failures:
        print("FAIL:", f)
    print("config key coverage regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
