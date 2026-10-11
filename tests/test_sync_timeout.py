#!/usr/bin/env python3
"""Regression tests for the synchronous runner (BUG-BB).

_run_script_sync(timeout=...) must kill and report a hung script; making it
ignore the timeout was caught by 0 tests. Also pins the success path: the JSON
artifact the script writes becomes the tool payload.
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import server  # noqa: E402


def main() -> int:
    failures = []
    tmp = Path(tempfile.mkdtemp(prefix="syncto_"))
    original_dir = server.SCRIPTS_DIR
    try:
        server.SCRIPTS_DIR = tmp

        hung = tmp / "hang.py"
        hung.write_text("import time\nwhile True:\n    time.sleep(1)\n", encoding="utf-8")
        # Run in a thread so a regression (timeout ignored) fails cleanly instead
        # of blocking the whole test run.
        import threading
        box = {}

        def call():
            try:
                box["res"] = server._run_script_sync("hang.py", {}, timeout=2)
            except Exception as e:  # noqa: BLE001
                box["res"] = {"status": "error", "error": f"raised {e!r}"}

        t = threading.Thread(target=call, daemon=True)
        t.start()
        t.join(timeout=25)
        if t.is_alive():
            failures.append("hung script was not killed: _run_script_sync still running after 25s (timeout ignored)")
        else:
            res = box.get("res") or {}
            if res.get("status") != "error" or "timed out" not in str(res.get("error")):
                failures.append(f"hung script was not reported as a timeout: {res}")

        ok = tmp / "ok.py"
        ok.write_text(
            "import argparse, json\n"
            "p = argparse.ArgumentParser(); p.add_argument('--output'); a = p.parse_args()\n"
            "json.dump({'hello': 'world'}, open(a.output, 'w'))\n",
            encoding="utf-8")
        res2 = server._run_script_sync("ok.py", {}, timeout=30)
        if res2.get("status") != "success" or res2.get("hello") != "world":
            failures.append(f"success path did not surface the JSON payload: {res2}")

        bad = tmp / "bad.py"
        bad.write_text("raise SystemExit(3)\n", encoding="utf-8")
        res3 = server._run_script_sync("bad.py", {}, timeout=30)
        if res3.get("status") != "error" or res3.get("exit_code") != 3:
            failures.append(f"non-zero exit was not surfaced: {res3}")
    finally:
        server.SCRIPTS_DIR = original_dir

    for f in failures:
        print("FAIL:", f)
    print("sync runner regression:", "PASS" if not failures else "FAIL")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
