#!/usr/bin/env python3
"""Regression test for BUG-AP: --config values must not be clobbered by defaults.

The CLIs built their override dict from argparse *defaults*, so an omitted flag
was treated as an explicit choice and silently overrode the config file:

    --config {"model": "MixC"}   ->  ran Turner anyway (rna_structure_prediction)
    --config {"models": ["MixC"]} -> ran Turner,Mix (model_comparison)
    --config {"model_type": "MixC", "epochs": ...} -> ignored (model_training_demo)

Contract asserted here:
  * a value taken from --config is honoured when the matching flag is omitted;
  * an explicitly passed flag still wins over the config.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY37 = ROOT / "env_py37" / "bin" / "python3"
INPUT = ROOT / "examples" / "data" / "test_short.fa"


def run(script, *args):
    return subprocess.run([str(PY37), str(ROOT / "scripts" / script), *args],
                          capture_output=True, text=True, cwd=str(ROOT))


def main() -> int:
    if not PY37.exists():
        print("SKIP: env_py37 not present")
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="cfg_"))
    failures = []

    # --- rna_structure_prediction: config model honoured, CLI wins ----------
    cfg = tmp / "rna.json"; cfg.write_text(json.dumps({"model": "MixC", "verbose": False}))
    out = tmp / "a.json"
    r = run("rna_structure_prediction.py", "--input", str(INPUT), "--output", str(out), "--config", str(cfg))
    if r.returncode != 0:
        failures.append(f"rna config run rc={r.returncode}")
    else:
        model = json.loads(out.read_text())["metadata"].get("model")
        if model != "MixC":
            failures.append(f"rna: config model ignored (ran {model!r})")

    out2 = tmp / "b.json"
    r = run("rna_structure_prediction.py", "--input", str(INPUT), "--output", str(out2),
            "--config", str(cfg), "--model", "Turner")
    if r.returncode != 0:
        failures.append(f"rna CLI-override run rc={r.returncode}")
    else:
        model = json.loads(out2.read_text())["metadata"].get("model")
        if model != "Turner":
            failures.append(f"rna: explicit --model did not win (got {model!r})")

    # --- model_comparison: config models honoured ---------------------------
    cfg2 = tmp / "mc.json"; cfg2.write_text(json.dumps({"models": ["MixC"], "verbose": True}))
    r = run("model_comparison.py", "--input", str(INPUT), "--output", str(tmp / "c.csv"),
            "--config", str(cfg2))
    if r.returncode != 0:
        failures.append(f"comparison config run rc={r.returncode}")
    else:
        ran = []
        for line in r.stdout.splitlines():
            if "Running model:" in line:
                ran.append(line.split("Running model:")[1].strip())
        if ran != ["MixC"]:
            failures.append(f"comparison: config models ignored (ran {ran})")

    # --- model_training_demo: config model_type/epochs honoured -------------
    cfg3 = tmp / "td.json"
    cfg3.write_text(json.dumps({"model_type": "MixC", "epochs": 1, "create_demo_data": True, "verbose": True}))
    r = run("model_training_demo.py", "--output", str(tmp / "td"), "--config", str(cfg3))
    if r.returncode != 0:
        failures.append(f"training config run rc={r.returncode}")
    elif "Model type: MixC" not in r.stdout:
        failures.append("training: config model_type ignored")

    # --- BUG-AQ: invalid configs must fail clearly, not cryptically ---------
    bad_cases = [
        ("badmodel.json", {"model": "Bogus"}, "invalid `model`"),
        ("badtype.json", {"gpu": "abc", "model": "Turner"}, "`gpu` must be an integer"),
        ("list.json", [1, 2, 3], "config must be a JSON object"),
    ]
    for name, payload, expect in bad_cases:
        cfg_path = tmp / name
        cfg_path.write_text(json.dumps(payload))
        r = run("rna_structure_prediction.py", "--input", str(INPUT),
                "--output", str(tmp / ("o_" + name)), "--config", str(cfg_path))
        out = r.stdout + r.stderr
        if r.returncode == 0:
            failures.append(f"{name}: invalid config exited 0")
        if expect not in out:
            failures.append(f"{name}: missing clear message ({expect!r}); got {out.strip()[-80:]!r}")

    for f in failures:
        print("FAIL:", f)
    print("config override + validation regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

# ---------------------------------------------------------------------------
# BUG-AQ: configs/README promises validation; load_config must enforce it.
# (appended as an additional entry point so the file stays single-purpose)
