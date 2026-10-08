#!/usr/bin/env python3
"""Test MCP server deployment readiness."""

import sys
import json
import subprocess
from datetime import datetime
from pathlib import Path

def test_mcp_server_deployment_readiness():
    """Test that MCP server is ready for deployment."""
    script_dir = Path(__file__).parent
    mcp_root = script_dir.parent
    server_path = mcp_root / "src" / "server.py"
    python_path = mcp_root / "env" / "bin" / "python3.10"

    results = {
        "test_date": datetime.now().isoformat(),
        "deployment_readiness": {},
        "issues": [],
        "ready_for_deployment": False
    }

    print("🚀 MCP Server Deployment Readiness Test")
    print("=" * 50)

    # Test 1: Server can start
    print("1. Testing server startup...")
    try:
        result = subprocess.run(
            [str(python_path), str(server_path), "--help"],
            capture_output=True, text=True, timeout=10,
            cwd=str(mcp_root)
        )
        startup_success = result.returncode == 0 and ("FastMCP" in result.stdout or "FastMCP" in result.stderr)
        results["deployment_readiness"]["server_startup"] = startup_success
        print(f"   {'✅ PASSED' if startup_success else '❌ FAILED'}")
        if not startup_success:
            results["issues"].append("Server failed to start")
    except Exception as e:
        results["deployment_readiness"]["server_startup"] = False
        results["issues"].append(f"Server startup error: {e}")
        print(f"   ❌ FAILED: {e}")

    # Test 2: Check tool definitions
    print("2. Testing tool definitions...")
    try:
        sys.path.insert(0, str(mcp_root / "src"))
        from server import mcp

        # Count tools by parsing source
        with open(server_path, 'r') as f:
            content = f.read()

        import re
        tool_count = len(re.findall(r'@mcp\.tool\(\)', content))
        expected_tools = {
            "get_job_status", "get_job_result", "get_job_log", "cancel_job", "list_jobs",
            "predict_rna_structure", "analyze_thermodynamics", "run_training_demo",
            "submit_model_comparison", "submit_batch_structure_prediction", "submit_large_dataset_analysis"
        }

        tool_names = set(re.findall(r'@mcp\.tool\(\)\ndef (\w+)\(', content))
        tools_complete = expected_tools.issubset(tool_names)

        results["deployment_readiness"]["tool_definitions"] = tools_complete
        results["deployment_readiness"]["tool_count"] = tool_count
        results["deployment_readiness"]["found_tools"] = list(tool_names)

        print(f"   {'✅ PASSED' if tools_complete else '❌ FAILED'} - Found {tool_count} tools")
        if not tools_complete:
            missing = expected_tools - tool_names
            results["issues"].append(f"Missing tools: {missing}")

    except Exception as e:
        results["deployment_readiness"]["tool_definitions"] = False
        results["issues"].append(f"Tool definition error: {e}")
        print(f"   ❌ FAILED: {e}")

    # Test 3: Check dependencies
    print("3. Testing dependencies...")
    try:
        deps_result = subprocess.run(
            [str(python_path), "-c", "import fastmcp, loguru, pathlib, json, subprocess; print('OK')"],
            capture_output=True, text=True, timeout=5,
            cwd=str(mcp_root)
        )
        deps_success = deps_result.returncode == 0 and "OK" in deps_result.stdout
        results["deployment_readiness"]["dependencies"] = deps_success
        print(f"   {'✅ PASSED' if deps_success else '❌ FAILED'}")
        if not deps_success:
            results["issues"].append("Missing dependencies")
    except Exception as e:
        results["deployment_readiness"]["dependencies"] = False
        results["issues"].append(f"Dependency error: {e}")
        print(f"   ❌ FAILED: {e}")

    # Test 4: Check file structure
    print("4. Testing file structure...")
    required_files = [
        "src/server.py",
        "src/jobs/manager.py",
        "scripts/rna_structure_prediction.py",
        "scripts/thermodynamic_analysis.py",
        "scripts/model_training_demo.py",
        "scripts/model_comparison.py",
        "examples/data/sample_rna.fa",
        "examples/data/test_short.fa"
    ]

    missing_files = []
    for file_path in required_files:
        if not (mcp_root / file_path).exists():
            missing_files.append(file_path)

    file_structure_ok = len(missing_files) == 0
    results["deployment_readiness"]["file_structure"] = file_structure_ok
    results["deployment_readiness"]["missing_files"] = missing_files

    print(f"   {'✅ PASSED' if file_structure_ok else '❌ FAILED'}")
    if missing_files:
        results["issues"].append(f"Missing files: {missing_files}")

    # Test 5: Check job manager
    print("5. Testing job manager...")
    try:
        from jobs.manager import job_manager
        jobs_result = job_manager.list_jobs()
        job_manager_ok = jobs_result.get("status") == "success"
        results["deployment_readiness"]["job_manager"] = job_manager_ok
        print(f"   {'✅ PASSED' if job_manager_ok else '❌ FAILED'}")
        if not job_manager_ok:
            results["issues"].append("Job manager not working")
    except Exception as e:
        results["deployment_readiness"]["job_manager"] = False
        results["issues"].append(f"Job manager error: {e}")
        print(f"   ❌ FAILED: {e}")

    # Test 6: Check paths and permissions
    print("6. Testing paths and permissions...")
    try:
        # Check if server file is executable
        server_readable = server_path.is_file() and server_path.stat().st_size > 0
        python_executable = python_path.is_file() and python_path.stat().st_mode & 0o111

        # Check if jobs directory is writable
        jobs_dir = mcp_root / "jobs"
        jobs_writable = jobs_dir.exists() and jobs_dir.is_dir()
        if not jobs_writable:
            jobs_dir.mkdir(parents=True, exist_ok=True)
            jobs_writable = True

        paths_ok = server_readable and python_executable and jobs_writable
        results["deployment_readiness"]["paths_permissions"] = paths_ok
        print(f"   {'✅ PASSED' if paths_ok else '❌ FAILED'}")

        if not paths_ok:
            issues = []
            if not server_readable: issues.append("server file not readable")
            if not python_executable: issues.append("python not executable")
            if not jobs_writable: issues.append("jobs directory not writable")
            results["issues"].append(f"Path/permission issues: {issues}")

    except Exception as e:
        results["deployment_readiness"]["paths_permissions"] = False
        results["issues"].append(f"Path/permission error: {e}")
        print(f"   ❌ FAILED: {e}")

    # Calculate overall readiness
    checks = results["deployment_readiness"]
    # Only count boolean values (exclude metadata like tool_count, found_tools, missing_files)
    boolean_checks = {k: v for k, v in checks.items() if isinstance(v, bool)}
    passed_checks = sum(1 for v in boolean_checks.values() if v is True)
    total_checks = len(boolean_checks)
    readiness_score = passed_checks / total_checks if total_checks > 0 else 0

    results["ready_for_deployment"] = readiness_score >= 0.85  # 85% threshold
    results["readiness_score"] = readiness_score
    results["passed_checks"] = passed_checks
    results["total_checks"] = total_checks

    print("\\n" + "=" * 50)
    print("📊 Deployment Readiness Summary")
    print("=" * 50)
    print(f"Passed Checks: {passed_checks}/{total_checks}")
    print(f"Readiness Score: {readiness_score*100:.1f}%")
    print(f"Ready for Deployment: {'✅ YES' if results['ready_for_deployment'] else '❌ NO'}")

    if results["issues"]:
        print("\\n🚨 Issues Found:")
        for issue in results["issues"]:
            print(f"  - {issue}")
    else:
        print("\\n🎉 No issues found!")

    # Generate deployment instructions
    if results["ready_for_deployment"]:
        print("\\n📋 Deployment Instructions:")
        print("1. Register with Claude Code:")
        print(f"   claude mcp add mxfold2 -- {python_path} {server_path}")
        print("\\n2. Verify installation:")
        print("   claude mcp list")
        print("\\n3. Test in Claude Code:")
        print("   Ask: 'What tools are available from mxfold2?'")

    return results

def main():
    """Run deployment readiness test."""
    results = test_mcp_server_deployment_readiness()

    # Save results
    script_dir = Path(__file__).parent
    reports_dir = script_dir.parent / "test_results"  # git-ignored (BUG-F)
    reports_dir.mkdir(exist_ok=True)

    report_file = reports_dir / "deployment_readiness.json"
    with open(report_file, 'w') as f:
        json.dump(results, f, indent=2)

    print(f"\\n📁 Full report saved to: {report_file}")

    return results["ready_for_deployment"]

if __name__ == "__main__":
    ready = main()
    sys.exit(0 if ready else 1)