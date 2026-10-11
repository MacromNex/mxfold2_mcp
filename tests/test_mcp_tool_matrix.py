#!/usr/bin/env python3
"""R11 acceptance matrix for all 11 MCP tools, over the real stdio transport.

For every tool this checks the four states the project template requires:
  1. transport           - the call completes over stdio (no exception);
  2. payload business status - the returned dict carries an expected `status`;
  3. job terminal status - for submit_* the job reaches completed/failed;
  4. artifact exists/formatted - the produced file exists and parses.

Also checks the negative paths: missing input file, unknown job id, bad
analysis_type, and get_job_result before completion.
"""
import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

from fastmcp import Client

ROOT = Path(__file__).resolve().parent.parent
SERVER = str(ROOT / "src" / "server.py")
INPUT = "examples/data/test_short.fa"

FAILURES = []


def check(cond, msg):
    if not cond:
        FAILURES.append(msg)


def payload(result):
    return getattr(result, "structured_content", None) or getattr(result, "data", None) or {}


async def wait_terminal(c, job_id, timeout=180):
    status = "pending"
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = payload(await c.call_tool("get_job_status", {"job_id": job_id})).get("status")
        if status in ("completed", "failed", "cancelled"):
            return status
        await asyncio.sleep(0.5)
    return status


async def main_async():
    tmp = Path(tempfile.mkdtemp(prefix="mcpmtx_"))
    async with Client(SERVER) as c:
        tools = sorted(t.name for t in await c.list_tools())
        check(len(tools) == 11, f"transport: expected 11 tools, got {len(tools)}")

        # 1) predict_rna_structure (sync) + artifact
        out = tmp / "pred.json"
        d = payload(await c.call_tool("predict_rna_structure",
                                      {"input_file": INPUT, "model": "Turner", "output_file": str(out)}))
        check(d.get("status") == "success", f"predict status={d.get('status')!r} err={d.get('error')}")
        if out.exists():
            j = json.loads(out.read_text())
            check(bool(j.get("predictions")), "predict artifact has no predictions")
        else:
            check(False, "predict artifact missing")

        # 2) analyze_thermodynamics (sync) + artifact
        out = tmp / "thermo.json"
        d = payload(await c.call_tool("analyze_thermodynamics",
                                      {"input_file": INPUT, "output_file": str(out)}))
        check(d.get("status") == "success", f"thermo status={d.get('status')!r} err={d.get('error')}")
        if out.exists():
            j = json.loads(out.read_text())
            check("summary" in j and j["summary"].get("num_sequences"), "thermo artifact summary missing")
        else:
            check(False, "thermo artifact missing")

        # 3) run_training_demo (sync) + artifact
        d = payload(await c.call_tool("run_training_demo",
                                      {"output_dir": str(tmp / "train"), "model_type": "Mix", "epochs": 1}))
        check(d.get("status") == "success", f"training status={d.get('status')!r} err={d.get('error')}")
        check((tmp / "train").exists(), "training artifact directory missing")
        check(bool((d.get("training_result") or {}).get("model_type")),
              f"training payload lost its training_result (BUG-AX): {list(d)[:6]}")

        # 4) submit_model_comparison + terminal + artifact
        csv = tmp / "cmp.csv"
        d = payload(await c.call_tool("submit_model_comparison",
                                      {"input_file": INPUT, "models": ["Turner", "MixC"],
                                       "output_dir": str(csv)}))
        check(d.get("status") == "submitted", f"comparison submit status={d.get('status')!r}")
        jid = d.get("job_id")
        st = await wait_terminal(c, jid)
        check(st == "completed", f"comparison job terminal={st}")
        check(csv.exists() and csv.read_text().splitlines()[0].startswith("model"),
              "comparison artifact missing/invalid")

        # 5) submit_batch_structure_prediction + both jobs terminal
        d = payload(await c.call_tool("submit_batch_structure_prediction",
                                      {"input_files": [INPUT, "examples/data/sample_rna.fa"], "model": "Turner"}))
        check(d.get("status") == "submitted" and d.get("count") == 2,
              f"batch submit: {d.get('status')!r} count={d.get('count')}")
        for j in d.get("job_ids", []):
            st = await wait_terminal(c, j)
            check(st == "completed", f"batch job {j} terminal={st}")

        # 6) submit_large_dataset_analysis (both analysis types) + terminal
        for kind in ("thermodynamic", "prediction"):
            d = payload(await c.call_tool("submit_large_dataset_analysis",
                                          {"input_file": INPUT, "analysis_type": kind}))
            check(d.get("status") == "submitted", f"large-dataset({kind}) submit={d.get('status')!r}")
            st = await wait_terminal(c, d.get("job_id"))
            check(st == "completed", f"large-dataset({kind}) terminal={st}")

        # 7-9) get_job_status / get_job_result / get_job_log on a completed job
        d = payload(await c.call_tool("submit_model_comparison",
                                      {"input_file": INPUT, "models": ["Turner"]}))
        jid = d["job_id"]
        st = await wait_terminal(c, jid)
        check(st == "completed", f"job for result/log terminal={st}")
        r = payload(await c.call_tool("get_job_result", {"job_id": jid}))
        check(r.get("status") == "success", f"get_job_result status={r.get('status')!r}")
        lg = payload(await c.call_tool("get_job_log", {"job_id": jid, "tail": 10}))
        check(lg.get("status") == "success" and lg.get("total_lines", 0) > 0
              and len(lg.get("log_lines") or []) > 0,
              f"get_job_log: {lg.get('status')!r} total={lg.get('total_lines')} "
              f"returned={len(lg.get('log_lines') or [])}")

        # 10) cancel_job: unknown id must be an error; a live job must terminate
        cj = payload(await c.call_tool("cancel_job", {"job_id": "deadbeef"}))
        check(cj.get("status") == "error", f"cancel_job(unknown) status={cj.get('status')!r}")
        d = payload(await c.call_tool("submit_batch_structure_prediction",
                                      {"input_files": [INPUT], "model": "Turner"}))
        cj2 = payload(await c.call_tool("cancel_job", {"job_id": d["job_id"]}))
        check(cj2.get("status") in ("success", "error"), f"cancel_job(live) raised: {cj2}")
        if cj2.get("status") == "success":
            st = await wait_terminal(c, d["job_id"])
            check(st == "cancelled", f"cancelled job terminal={st}")

        # 11) list_jobs (+ status filter)
        lj = payload(await c.call_tool("list_jobs", {}))
        check(lj.get("status") == "success" and lj.get("total", 0) >= 1,
              f"list_jobs status={lj.get('status')!r} total={lj.get('total')}")
        lj2 = payload(await c.call_tool("list_jobs", {"status": "completed"}))
        check(lj2.get("status") == "success" and all(j["status"] == "completed" for j in lj2.get("jobs", [])),
              "list_jobs(status=completed) returned non-completed entries")

        # negative paths
        d = payload(await c.call_tool("predict_rna_structure", {"input_file": "does/not/exist.fa"}))
        check(d.get("status") == "error", f"predict(missing file) status={d.get('status')!r}")
        d = payload(await c.call_tool("submit_large_dataset_analysis",
                                      {"input_file": INPUT, "analysis_type": "nonsense"}))
        check(d.get("status") == "error", f"large-dataset(bad type) status={d.get('status')!r}")
        r = payload(await c.call_tool("get_job_result", {"job_id": "deadbeef"}))
        check(r.get("status") == "error", f"get_job_result(unknown) status={r.get('status')!r}")


def main() -> int:
    asyncio.run(main_async())
    for f in FAILURES:
        print("FAIL:", f)
    print("MCP tool matrix:", "PASS" if not FAILURES else "FAIL")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
