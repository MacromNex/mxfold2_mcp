#!/usr/bin/env python3
"""Unit tests for the documented shared library (scripts/lib).

scripts/README.md advertises lib/io.py (FASTA/JSON/CSV/BPSEQ I/O) and
lib/utils.py (validation, timing, model info). Several of those helpers were not
referenced anywhere, so nothing verified them. These are the L1 contract tests.
"""
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from lib.io import (load_json, save_json, load_fasta_simple, save_csv,  # noqa: E402
                    save_bpseq, parse_dot_bracket)
from lib.utils import (validate_rna_sequence, timing_context, ensure_directory,  # noqa: E402
                       safe_filename, get_model_info)


def main() -> int:
    failures = []
    tmp = Path(tempfile.mkdtemp(prefix="libtest_"))

    def check(cond, msg):
        if not cond:
            failures.append(msg)

    # --- JSON round trip -----------------------------------------------------
    j = tmp / "a" / "b.json"
    save_json({"k": [1, 2]}, j)
    check(j.exists(), "save_json did not create the file (incl. parent dirs)")
    check(load_json(j) == {"k": [1, 2]}, "load_json/save_json round trip failed")

    # --- FASTA ---------------------------------------------------------------
    fa = tmp / "multi.fa"
    fa.write_text(">s1\nACGT\nACGT\n>s2 desc\nGGGG")
    seqs = load_fasta_simple(fa)
    check(len(seqs) == 2, f"load_fasta_simple returned {len(seqs)} records, expected 2")
    if len(seqs) == 2:
        check(seqs[0] == {"header": "s1", "sequence": "ACGTACGT"},
              f"multi-line sequence not joined: {seqs[0]}")
        check(seqs[1]["header"] == "s2 desc", f"header parsed wrong: {seqs[1]}")
        check(seqs[1]["sequence"] == "GGGG", f"last record (no trailing newline) wrong: {seqs[1]}")
    check(load_fasta_simple(tmp / "empty.fa") == [] if (tmp / "empty.fa").write_text("") is not None else True,
          "empty FASTA should load as []")
    hdr_only = tmp / "hdr.fa"; hdr_only.write_text(">only\n")
    check(len(load_fasta_simple(hdr_only)) == 1, "header-only FASTA should still yield its record")

    # --- CSV -----------------------------------------------------------------
    csv_path = tmp / "c.csv"
    rows = save_csv([{"a": 1, "b": 2}, {"a": 3, "b": 4}], csv_path)
    check(rows == 2, f"save_csv returned {rows}, expected 2")
    check(csv_path.exists(), "save_csv did not write a file for non-empty data")
    check(csv_path.read_text().splitlines()[0] == "a,b", "save_csv header wrong")
    empty_csv = tmp / "empty.csv"
    empty_rows = save_csv([], empty_csv)
    check(empty_csv.exists(), "save_csv produced no file for empty data")
    check(empty_rows == 0, f"save_csv(empty) returned {empty_rows}, expected 0")
    hdr_csv = tmp / "hdr.csv"
    save_csv([], hdr_csv, fieldnames=["a", "b"])
    check(hdr_csv.read_text().strip() == "a,b", "save_csv(fieldnames) should write a header")

    # --- dot-bracket / BPSEQ -------------------------------------------------
    pairs = parse_dot_bracket("((..))")
    check(pairs == {1: 6, 6: 1, 2: 5, 5: 2}, f"parse_dot_bracket nested pairs wrong: {pairs}")
    check(parse_dot_bracket("(..") == {}, f"unbalanced '(' should stay unpaired: {parse_dot_bracket('(..')}")
    check(parse_dot_bracket("..)") == {}, f"stray ')' should be ignored: {parse_dot_bracket('..)')}")
    bp = tmp / "x.bpseq"; save_bpseq("GGGGAAAACCCC", "((((....))))", "s1", bp)
    lines = bp.read_text().splitlines()
    check(lines[0] == "# s1", "BPSEQ header wrong")
    check(lines[1] == "1\tG\t12" and lines[4] == "4\tG\t9", f"BPSEQ pairing wrong: {lines[1:5]}")

    # --- utils ---------------------------------------------------------------
    check(validate_rna_sequence("AUGCaugc") is True, "validate_rna_sequence rejected valid RNA")
    check(validate_rna_sequence("AUGT") is False, "validate_rna_sequence accepted DNA T")
    check(validate_rna_sequence("AUGX") is False, "validate_rna_sequence accepted invalid letter")
    check(ensure_directory(tmp / "d" / "e").is_dir(), "ensure_directory did not create dirs")
    raw_name = 'a<b>:c"/d\\e|f?g*h'
    safe = safe_filename(raw_name)
    check(safe == "a_b__c__d_e_f_g_h", f"safe_filename wrong: {safe!r} (input {raw_name!r})")
    with timing_context("t") as timer:
        time.sleep(0.01)
    check(isinstance(timer.elapsed, float) and timer.elapsed >= 0.01,
          f"timing_context.elapsed not set after the block: {timer.elapsed}")
    info = get_model_info("Turner")
    check(isinstance(info, dict) and info, "get_model_info('Turner') returned nothing")
    check(isinstance(get_model_info("NoSuchModel"), dict), "get_model_info(unknown) should still be a dict")

    for f in failures:
        print("FAIL:", f)
    print("lib io/utils regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
