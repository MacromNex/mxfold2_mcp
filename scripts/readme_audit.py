#!/usr/bin/env python3
"""Machine-checkable audit of README.md (MCP-project verification template).

Static checks (default, no side effects):
  * every ``@mcp.tool()`` in src/server.py appears in a README ``Tool`` table,
    and its parameter list matches the server signature;
  * the Table of Contents lists every H2 heading;
  * paths referenced from README (``@dir/file`` and backticked paths) exist;
  * the scripts table only names files that exist in scripts/;
  * every fenced ```bash block is classified runnable or explicitly skipped
    with a reason - nothing is silently omitted.

``--run`` additionally executes the runnable blocks in a fresh shell
(``bash -c``, i.e. no activated environment) and records each exit code.

Exit code is non-zero if any static check fails or a runnable block fails.

Usage:
    mamba run -p ./env python scripts/readme_audit.py
    mamba run -p ./env python scripts/readme_audit.py --run --out report.md
"""
import argparse
import ast
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
SERVER = ROOT / "src" / "server.py"
BLOCK_RE = re.compile(r"```bash\n(.*?)\n```", re.S)
TABLE_SEP_RE = re.compile(r"^\s*\|[\s:|-]+\|\s*$")

# A block matching any of these is never auto-executed (reason, shown in the report).
SKIP_RULES = [
    (r"mamba create", "创建 conda 环境（重、耗时）"),
    (r"git clone", "网络克隆（重）"),
    (r"pip install", "安装依赖（改环境）"),
    (r"claude mcp (add|remove|list|get)", "写入/读取用户级 Claude 配置"),
    (r"\bnpx\b", "启动长期运行的 Inspector UI"),
    (r"fastmcp (dev|install|run)", "长期运行 UI / 注册到客户端"),
    (r"^\s*gemini\b", "宿主未安装 gemini（既定跳过范围）"),
    (r"rm -rf", "破坏性命令"),
    (r"\bchmod\b", "修改权限"),
    (r"(conda|mamba)\s+activate", "需要 shell init"),
    (r"^\s*source\s", "需要 shell init"),
    (r"tail -f", "会阻塞"),
    (r"netstat", "不可移植（stdio 无端口）"),
    (r"^\s*export\s", "仅设置 shell 变量"),
    (r"^\s*which\s", "信息查询"),
    (r"cd /path/to", "占位路径"),
    (r"src/server\.py --help", "启动 stdio 服务器（不是真 help）"),
    (r"^\s*claude\s*$", "交互式启动 Claude Code"),
    (r"mkdir -p /custom", "占位路径（会创建 /custom）"),
    (r"^\s*ps -ef", "信息查询"),
    (r"^\s*ls -", "信息查询"),
    (r"SCRIPT_NAME|CONFIG_FILE|--input FILE|configs/custom\.json|--config config\.json",
     "占位符示例（FILE/SCRIPT_NAME/CONFIG_FILE）"),
    (r"--gpu\s+\d+", "需要 CUDA 设备（本机无 GPU；见 INSTALLATION §Troubleshooting-6）"),
    (r"readme_audit\.py.*--run", "自引用：审计自身（其中 --run 会递归）"),
]

RUN_RULES = [
    r"^mamba run -p \./env",
    r"^\./env/bin/python ",
    r"^mkdir -p results",
    r"^for f in examples/data/\*\.fa; do$",
    r"^done$",
]


def readme_text() -> str:
    return README.read_text(encoding="utf-8")


def tokens(text: str):
    """Split raw text into argv-style tokens like mxfold2's fromfile parser."""
    return text.split()


def server_tools():
    tree = ast.parse(SERVER.read_text(encoding="utf-8"))
    names, sigs = [], {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            sigs[node.name] = [a.arg for a in node.args.args]
    for m in re.finditer(r"@mcp\.tool\(\)\s*\ndef (\w+)\(", SERVER.read_text(encoding="utf-8")):
        names.append(m.group(1))
    return names, sigs


def markdown_tables(text: str):
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and TABLE_SEP_RE.match(lines[i + 1]):
            header = [c.strip() for c in lines[i].strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            yield header, rows
        else:
            i += 1


def check_tools():
    names, sigs = server_tools()
    problems, documented = [], {}
    for header, rows in markdown_tables(readme_text()):
        if not header or header[0].strip("`").lower() != "tool":
            continue
        has_params = len(header) >= 3 and header[2].lower().startswith("param")
        for row in rows:
            name = row[0].strip("`").strip()
            if name in sigs:
                documented[name] = (
                    [p.strip().strip("`") for p in row[2].split(",") if p.strip()]
                    if has_params and len(row) >= 3 else None
                )
    for t in names:
        if t not in documented:
            problems.append(f"tool `{t}` missing from a README tool table")
        elif documented[t] is not None and documented[t] != sigs[t]:
            problems.append(f"tool `{t}` params doc={documented[t]} server={sigs[t]}")
    for t in documented:
        if t not in names:
            problems.append(f"README documents unknown tool `{t}`")
    return names, documented, problems


def check_bare_commands():
    """Shipped docs must not put bare `python`/`pip` in a fenced bash block.

    A fresh shell has no `python` on PATH (and `pip` would target the system
    interpreter); the docs consistently use `mamba run -p ./env[X] ...`.
    """
    problems = []
    for rel in DOCS:
        path = ROOT / rel
        if not path.exists():
            continue
        for n, block in enumerate(BLOCK_RE.findall(path.read_text(encoding="utf-8")), 1):
            for line in block.splitlines():
                cmd = line.strip()
                if not cmd or cmd.startswith("#"):
                    continue
                if re.match(r"^(python|pip)\s", cmd):
                    problems.append(
                        f"{rel} block {n}: bare `{cmd.split()[0]}` - use mamba run -p ./env[X] ...")
    return problems


def check_config_keys():
    """Shipped configs must only contain keys the scripts actually honour.

    Templates used to carry nested sections (output/analysis/model_parameters/...)
    that no script read, so editing them silently did nothing.
    """
    import ast as _ast
    import json as _json

    pairs = {
        "default_config.json": None,
        "rna_structure_prediction_config.json": ROOT / "scripts" / "rna_structure_prediction.py",
        "model_comparison_config.json": ROOT / "scripts" / "model_comparison.py",
        "thermodynamic_analysis_config.json": ROOT / "scripts" / "thermodynamic_analysis.py",
        "model_training_demo_config.json": ROOT / "scripts" / "model_training_demo.py",
    }
    common = {"gpu", "seed", "verbose"}
    problems = []
    for cfg_name, script in pairs.items():
        cfg_path = ROOT / "configs" / cfg_name
        if not cfg_path.exists():
            problems.append(f"configs/{cfg_name} is referenced but missing")
            continue
        keys = {k for k in _json.loads(cfg_path.read_text(encoding="utf-8")) if not k.startswith("_")}
        if script is None:
            allowed = common
        else:
            src = script.read_text(encoding="utf-8")
            allowed = set()
            for node in _ast.parse(src).body:
                if isinstance(node, _ast.Assign) and getattr(node.targets[0], "id", "") == "DEFAULT_CONFIG":
                    allowed = {k.value for k in node.value.keys if isinstance(k, _ast.Constant)}
            allowed |= set(re.findall(r'config\["(\w+)"\]', src))
            allowed |= set(re.findall(r'config\.get\("(\w+)"', src))
            allowed |= set(re.findall(r'overrides\["(\w+)"\]', src))
        unexplained = sorted(keys - allowed)
        if unexplained:
            problems.append(f"configs/{cfg_name}: keys no script honours: {unexplained}")
    return problems


def check_toc():
    text = readme_text()
    h2 = [h for h in re.findall(r"^## (.+)$", text, re.M) if h != "Table of Contents"]
    toc = re.findall(r"^- \[(.+?)\]\(#", text, re.M)
    return h2, [h for h in h2 if h not in toc]


def check_refs():
    text = readme_text()
    cand = set(re.findall(r"@((?:examples|configs|scripts|tests)/[A-Za-z0-9_./-]+)", text))
    cand |= set(re.findall(r"`((?:examples|configs|scripts|tests|src)/[A-Za-z0-9_./-]+\.(?:py|json|fa|md|sh))`", text))
    return sorted(p for p in cand if not (ROOT / p).exists())


def check_script_params():
    """Every argparse flag of a scripts/*.py CLI must appear in its README table.

    The README's Local Usage section lists each script's parameters; a flag that
    exists in argparse but not in that table is undiscoverable from the README.
    """
    body = readme_text().split("## Local Usage (Scripts)")
    if len(body) < 2:
        return []
    body = body[1].split("## MCP Server Installation")[0]
    problems = []
    parts = re.split(r"^#### (.+)$", body, flags=re.M)
    for i in range(1, len(parts) - 1, 2):
        chunk = parts[i + 1]
        m = re.search(r"scripts/(\w+\.py)", chunk)
        if not m:
            continue
        script = ROOT / "scripts" / m.group(1)
        if not script.exists():
            continue
        actual = set(re.findall(r"add_argument\('(--[a-z-]+)'", script.read_text(encoding="utf-8")))
        doc = set(re.findall(r"`(--[a-z-]+)", chunk))
        for flag in sorted(actual - doc):
            problems.append(f"{m.group(1)}: README Parameters table omits `{flag}`")
    return problems


def check_scripts_table():
    text = readme_text()
    listed = set(re.findall(r"`scripts/(\w+\.py)`", text))
    actual = {p.name for p in (ROOT / "scripts").glob("*.py")}
    return sorted(actual), listed, sorted(listed - actual)


def logical_lines(block: str):
    """Join backslash continuations, drop blanks/comments."""
    out, buf = [], ""
    for raw in block.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        buf = f"{buf} {stripped}".strip() if buf else stripped
        if buf.endswith("\\"):
            buf = buf[:-1].rstrip()
            continue
        out.append(buf)
        buf = ""
    if buf:
        out.append(buf)
    return out


DOCS = ("README.md", "INSTALLATION.md", "scripts/README.md", "configs/README.md")


def classify_blocks(path: Path = None):
    text = readme_text() if path is None else path.read_text(encoding="utf-8")
    blocks = []
    for n, b in enumerate(BLOCK_RE.findall(text), 1):
        reason = next((why for pat, why in SKIP_RULES if re.search(pat, b, re.M)), None)
        lines = logical_lines(b)
        runnable = bool(lines) and reason is None and all(
            any(re.search(r, ln) for r in RUN_RULES) for ln in lines
        )
        blocks.append({"n": n, "doc": str((path or README).relative_to(ROOT)), "text": b.strip(),
                       "lines": lines, "runnable": runnable, "reason": reason})
    return blocks


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="execute the runnable README blocks")
    ap.add_argument("--out", help="write the markdown checklist here")
    args = ap.parse_args()

    problems = []
    names, documented, tool_problems = check_tools()
    problems += tool_problems
    h2, toc_missing = check_toc()
    problems += [f"H2 not in ToC: {h}" for h in toc_missing]
    refs_missing = check_refs()
    problems += [f"referenced path missing: {p}" for p in refs_missing]
    actual_scripts, listed_scripts, bad_scripts = check_scripts_table()
    problems += [f"scripts table lists unknown file: {s}" for s in bad_scripts]
    problems += check_script_params()
    problems += check_bare_commands()
    problems += check_config_keys()

    per_doc = {}
    for doc in DOCS:
        per_doc[doc] = classify_blocks(ROOT / doc)
    blocks = [b for doc in DOCS for b in per_doc[doc]]
    runnable = [b for b in blocks if b["runnable"]]
    skipped = [b for b in blocks if not b["runnable"]]

    results = {}
    if args.run:
        for doc in DOCS:
            for b in per_doc[doc]:
                if not b["runnable"]:
                    continue
                proc = subprocess.run(["bash", "-c", b["text"]], cwd=str(ROOT),
                                      capture_output=True, text=True, timeout=1200)
                key = f"{doc}#{b['n']}"
                results[key] = proc.returncode
                if proc.returncode != 0:
                    problems.append(f"{key} exited {proc.returncode}: {b['lines'][0][:70]}")

    L = []
    L.append("# README 逐条受控检查表（自动生成）\n\n")
    L.append(f"- 生成命令：`python scripts/readme_audit.py{' --run' if args.run else ''}`\n")
    L.append(f"- 工具：{len(names)} 个（名称+参数列比对）\n")
    L.append(f"- ToC：H2 {len(h2)} 个，缺失 {len(toc_missing)}\n")
    L.append(f"- 引用路径缺失：{len(refs_missing)}\n")
    L.append(f"- 代码块：{len(blocks)} 个 → 可自动执行 {len(runnable)}，显式跳过 {len(skipped)}\n\n")
    def label(b):
        return f"{b['doc']}#{b['n']}"

    L.append("## 可自动执行的块\n\n| 块 | 命令 | 退出码 | 判定 |\n|---|---|---|---|\n")
    for b in runnable:
        rc = results.get(label(b), "-")
        verdict = "-" if rc == "-" else ("✅" if rc == 0 else "❌")
        L.append(f"| {label(b)} | `{' '.join(b['lines'])[:74]}` | {rc} | {verdict} |\n")
    L.append("\n## 显式跳过（含原因）\n\n| 块 | 命令 | 原因 |\n|---|---|---|\n")
    for b in skipped:
        first = b["lines"][0] if b["lines"] else b["text"].splitlines()[0]
        L.append(f"| {label(b)} | `{first[:74]}` | {b['reason'] or '非自动可执行（占位/交互/信息性）'} |\n")
    if problems:
        L.append("\n## 失败项\n\n")
        L.extend(f"- ❌ {p}\n" for p in problems)

    report = "".join(L)
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
        print(f"report written to {args.out}")
    else:
        print(report)
    print(f"\nREADME AUDIT: {'PASS' if not problems else 'FAIL'} "
          f"(tools={len(names)}, blocks={len(blocks)}, runnable={len(runnable)})")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
