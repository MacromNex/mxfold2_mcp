#!/usr/bin/env python3
"""Regression tests for BUG-AK (false-green empty input) and BUG-AL (BPSEQ drop).

BUG-AK: an empty or header-less FASTA produced 0 sequences yet the scripts
printed "✅ Success: Processed 0 sequences" / "Compared 1/1 models" and exited 0.
thermodynamic_analysis.py already guarded this; rna_structure_prediction.py and
model_comparison.py did not.

BUG-AL: `--output x.bpseq` on a multi-sequence input silently wrote only the
FIRST sequence while reporting all N as processed.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY37 = ROOT / "env_py37" / "bin" / "python3"


def run(script, *args):
    return subprocess.run([str(PY37), str(ROOT / "scripts" / script), *args],
                          capture_output=True, text=True, cwd=str(ROOT))


def main() -> int:
    if not PY37.exists():
        print("SKIP: env_py37 not present")
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="guards_"))
    empty = tmp / "empty.fa"; empty.write_text("")
    noheader = tmp / "noheader.fa"; noheader.write_text("GGAUGGAUGU\n")
    one = tmp / "one.fa"; one.write_text(">s1\nGGGGAAAACCCC\n")

    failures = []

    # BUG-AK: zero sequences must be an error, for every script that folds
    for script, extra in (("rna_structure_prediction.py", ["--model", "Turner"]),
                          ("model_comparison.py", ["--models", "Turner"]),
                          ("thermodynamic_analysis.py", [])):
        out = tmp / (script.replace(".py", "") + ".json")
        r = run(script, "--input", str(empty), "--output", str(out), *extra)
        if r.returncode == 0:
            failures.append(f"{script}: empty FASTA exited 0")
        if "✅" in r.stdout and "0 sequences" in r.stdout:
            failures.append(f"{script}: empty FASTA printed a success headline")

    r = run("rna_structure_prediction.py", "--input", str(noheader),
            "--output", str(tmp / "nh.json"), "--model", "Turner")
    if r.returncode == 0:
        failures.append("rna_structure_prediction.py: header-less FASTA exited 0")

    # BUG-AO: the use-case examples must not report success on empty input either
    for example, extra in (("use_case_1_basic_prediction.py", ["--model", "Turner"]),
                           ("use_case_2_model_comparison.py", ["--models", "Turner"])):
        script = ROOT / "examples" / example
        for bad in (empty, noheader):
            proc = subprocess.run([str(PY37), str(script), "--input", str(bad), *extra],
                                  capture_output=True, text=True, cwd=str(ROOT))
            if proc.returncode == 0:
                failures.append(f"{example}: {bad.name} exited 0")
            if "successfully" in proc.stdout:
                failures.append(f"{example}: {bad.name} printed a success headline")

    # BUG-AL: multi-sequence -> .bpseq must not silently drop sequences
    multi = ROOT / "examples" / "data" / "sample_rna.fa"
    r = run("rna_structure_prediction.py", "--input", str(multi),
            "--output", str(tmp / "multi.bpseq"), "--model", "Turner")
    if r.returncode == 0:
        failures.append("multi-sequence .bpseq exited 0 (sequences silently dropped)")
    if "can hold only one" not in (r.stdout + r.stderr):
        failures.append("multi-sequence .bpseq gave no clear explanation")

    # single sequence still works, and JSON still takes many sequences
    single = run("rna_structure_prediction.py", "--input", str(one),
                 "--output", str(tmp / "one.bpseq"), "--model", "Turner")
    if single.returncode != 0 or not (tmp / "one.bpseq").exists():
        failures.append(f"single-sequence .bpseq broke: rc={single.returncode}")
    many = run("rna_structure_prediction.py", "--input", str(multi),
               "--output", str(tmp / "many.json"), "--model", "Turner")
    if many.returncode != 0:
        failures.append(f"multi-sequence JSON broke: rc={many.returncode}")

    for f in failures:
        print("FAIL:", f)
    print("input guard / bpseq regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
