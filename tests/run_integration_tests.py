#!/usr/bin/env python3
"""Automated integration test runner for MCP server."""

import json
import subprocess
import time
import sys
from datetime import datetime
from pathlib import Path

class MCPTestRunner:
    def __init__(self, server_path: str, python_path: str):
        self.server_path = Path(server_path).resolve()
        self.python_path = Path(python_path).resolve()
        self.mcp_root = self.server_path.parent.parent
        self.results = {
            "test_date": datetime.now().isoformat(),
            "server_path": str(self.server_path),
            "python_path": str(self.python_path),
            "tests": {},
            "issues": [],
            "summary": {}
        }

    def test_server_startup(self) -> bool:
        """Test that server starts without errors."""
        print("🔍 Testing server startup...")
        try:
            # Test server startup with help flag
            result = subprocess.run(
                [str(self.python_path), str(self.server_path), "--help"],
                capture_output=True, text=True, timeout=10,
                cwd=str(self.mcp_root)
            )
            success = result.returncode == 0 and ("FastMCP" in result.stdout or "FastMCP" in result.stderr)

            self.results["tests"]["server_startup"] = {
                "status": "passed" if success else "failed",
                "output": result.stdout[:500] + "..." if len(result.stdout) > 500 else result.stdout,
                "error": result.stderr
            }

            print(f"   {'✅ PASSED' if success else '❌ FAILED'}")
            return success

        except subprocess.TimeoutExpired:
            self.results["tests"]["server_startup"] = {"status": "error", "error": "Startup timeout"}
            print("   ❌ FAILED - Timeout")
            return False
        except Exception as e:
            self.results["tests"]["server_startup"] = {"status": "error", "error": str(e)}
            print(f"   ❌ FAILED - {e}")
            return False

    def test_tool_counting(self) -> bool:
        """Test that all expected tools are available."""
        print("🔍 Testing tool counting...")
        try:
            # Count tools by parsing source
            with open(self.server_path, 'r') as f:
                content = f.read()

            import re
            tool_count = len(re.findall(r'@mcp\.tool\(\)', content))
            tool_names = re.findall(r'@mcp\.tool\(\)\ndef (\w+)\(', content)

            # The README advertises an exact set of 11 tools; a ">= 10" threshold
            # let a tool disappear from the MCP surface unnoticed (BUG-AT).
            expected = {
                "get_job_status", "get_job_result", "get_job_log", "cancel_job", "list_jobs",
                "predict_rna_structure", "analyze_thermodynamics", "run_training_demo",
                "submit_model_comparison", "submit_batch_structure_prediction",
                "submit_large_dataset_analysis",
            }
            success = set(tool_names) == expected

            self.results["tests"]["tool_counting"] = {
                "status": "passed" if success else "failed",
                "tool_count": tool_count,
                "tool_names": tool_names,
                "error": None if success else "Insufficient tools found"
            }

            print(f"   {'✅ PASSED' if success else '❌ FAILED'} - Found {tool_count} tools")
            for name in tool_names:
                print(f"     - {name}")
            return success

        except Exception as e:
            self.results["tests"]["tool_counting"] = {"status": "error", "error": str(e)}
            print(f"   ❌ FAILED - {e}")
            return False

    def test_imports(self) -> bool:
        """Test that server imports work correctly."""
        print("🔍 Testing imports...")
        try:
            # Test imports
            result = subprocess.run(
                [str(self.python_path), "-c", "from src.server import mcp; print('Import successful')"],
                capture_output=True, text=True, timeout=10,
                cwd=str(self.mcp_root)
            )
            success = result.returncode == 0 and "Import successful" in result.stdout

            self.results["tests"]["imports"] = {
                "status": "passed" if success else "failed",
                "output": result.stdout,
                "error": result.stderr
            }

            print(f"   {'✅ PASSED' if success else '❌ FAILED'}")
            if not success and result.stderr:
                print(f"     Error: {result.stderr}")
            return success

        except Exception as e:
            self.results["tests"]["imports"] = {"status": "error", "error": str(e)}
            print(f"   ❌ FAILED - {e}")
            return False

    def test_job_manager(self) -> bool:
        """Test that job manager works correctly."""
        print("🔍 Testing job manager...")
        try:
            # Test job manager import and basic functionality
            test_code = """
import sys
sys.path.insert(0, 'src')
from jobs.manager import job_manager
jobs = job_manager.list_jobs()
print(f"Job manager works: {jobs['status']}")
"""
            result = subprocess.run(
                [str(self.python_path), "-c", test_code],
                capture_output=True, text=True, timeout=10,
                cwd=str(self.mcp_root)
            )
            success = result.returncode == 0 and "Job manager works: success" in result.stdout

            self.results["tests"]["job_manager"] = {
                "status": "passed" if success else "failed",
                "output": result.stdout,
                "error": result.stderr
            }

            print(f"   {'✅ PASSED' if success else '❌ FAILED'}")
            return success

        except Exception as e:
            self.results["tests"]["job_manager"] = {"status": "error", "error": str(e)}
            print(f"   ❌ FAILED - {e}")
            return False

    def test_example_data(self) -> bool:
        """Test that example data exists and is readable."""
        print("🔍 Testing example data...")
        try:
            examples_dir = self.mcp_root / "examples" / "data"
            data_files = list(examples_dir.glob("*.fa"))

            success = len(data_files) > 0

            self.results["tests"]["example_data"] = {
                "status": "passed" if success else "failed",
                "data_files": [str(f) for f in data_files],
                "count": len(data_files)
            }

            print(f"   {'✅ PASSED' if success else '❌ FAILED'} - Found {len(data_files)} data files")
            for f in data_files:
                print(f"     - {f.name}")
            return success

        except Exception as e:
            self.results["tests"]["example_data"] = {"status": "error", "error": str(e)}
            print(f"   ❌ FAILED - {e}")
            return False

    def test_scripts_availability(self) -> bool:
        """Test that required scripts exist and are accessible."""
        print("🔍 Testing scripts availability...")
        try:
            scripts_dir = self.mcp_root / "scripts"
            required_scripts = [
                "rna_structure_prediction.py",
                "thermodynamic_analysis.py",
                "model_training_demo.py",
                "model_comparison.py"
            ]

            missing_scripts = []
            for script in required_scripts:
                script_path = scripts_dir / script
                if not script_path.exists():
                    missing_scripts.append(script)

            success = len(missing_scripts) == 0

            self.results["tests"]["scripts_availability"] = {
                "status": "passed" if success else "failed",
                "required_scripts": required_scripts,
                "missing_scripts": missing_scripts,
                "scripts_dir": str(scripts_dir)
            }

            print(f"   {'✅ PASSED' if success else '❌ FAILED'}")
            if missing_scripts:
                print(f"     Missing: {missing_scripts}")
            else:
                print(f"     All {len(required_scripts)} scripts found")
            return success

        except Exception as e:
            self.results["tests"]["scripts_availability"] = {"status": "error", "error": str(e)}
            print(f"   ❌ FAILED - {e}")
            return False

    def test_end_to_end_tool(self) -> bool:
        """Submit a real job and require terminal completion + a result.

        Without this the suite only performed static checks yet printed
        "Ready for Production: YES" while every async tool was broken (BUG-B).
        """
        print("\U0001f50d Testing end-to-end tool (submit -> terminal -> result)...")
        code = (
            "import sys, time\n"
            "sys.path.insert(0, 'src')\n"
            "import server\n"
            "r = server.submit_batch_structure_prediction("
            "['examples/data/test_short.fa'], model='Turner')\n"
            "jid = r['job_id']\n"
            "st = 'pending'\n"
            "for _ in range(240):\n"
            "    st = server.get_job_status(jid)['status']\n"
            "    if st in ('completed', 'failed', 'cancelled'):\n"
            "        break\n"
            "    time.sleep(0.5)\n"
            "res = server.get_job_result(jid)\n"
            "print('E2E', st, res.get('status'), len(res.get('result', {}).get('predictions', [])) if res.get('status') == 'success' else 0)\n"
        )
        try:
            result = subprocess.run(
                [str(self.python_path), "-c", code],
                capture_output=True, text=True, timeout=240, cwd=str(self.mcp_root),
            )
            line = ""
            for ln in result.stdout.splitlines():
                if ln.startswith("E2E "):
                    line = ln
            parts = line.split()
            ok = result.returncode == 0 and len(parts) >= 3 and parts[1] == "completed" and parts[2] == "success"
            self.results["tests"]["end_to_end_tool"] = {
                "status": "passed" if ok else "failed",
                "e2e": line,
                "error": result.stderr[-500:],
            }
            mark = "\u2705 PASSED" if ok else "\u274c FAILED"
            print(f"   {mark} - {line}")
            return ok
        except Exception as e:
            self.results["tests"]["end_to_end_tool"] = {"status": "error", "error": str(e)}
            print(f"   \u274c FAILED - {e}")
            return False

    def run_all_tests(self) -> bool:
        """Run all tests and generate report."""
        print("=" * 60)
        print("🧪 MCP Server Integration Tests")
        print("=" * 60)

        tests = [
            self.test_server_startup,
            self.test_imports,
            self.test_tool_counting,
            self.test_job_manager,
            self.test_example_data,
            self.test_scripts_availability,
            self.test_end_to_end_tool
        ]

        passed = 0
        total = len(tests)

        for test in tests:
            if test():
                passed += 1
            print()

        # Generate summary
        self.results["summary"] = {
            "total_tests": total,
            "passed": passed,
            "failed": total - passed,
            "pass_rate": f"{passed/total*100:.1f}%" if total > 0 else "0%",
            "ready_for_production": passed == total
        }

        print("=" * 60)
        print("📊 Test Summary")
        print("=" * 60)
        print(f"Total Tests: {total}")
        print(f"Passed: {passed}")
        print(f"Failed: {total - passed}")
        print(f"Pass Rate: {self.results['summary']['pass_rate']}")
        print(f"Ready for Production: {'✅ YES' if self.results['summary']['ready_for_production'] else '❌ NO'}")

        return passed == total

    def generate_report(self) -> str:
        """Generate JSON report."""
        return json.dumps(self.results, indent=2)

def main():
    """Main test runner."""
    # Determine paths
    script_dir = Path(__file__).parent
    mcp_root = script_dir.parent
    server_path = mcp_root / "src" / "server.py"
    python_path = mcp_root / "env" / "bin" / "python3.10"

    if not server_path.exists():
        print(f"❌ Server not found: {server_path}")
        return False

    if not python_path.exists():
        print(f"❌ Python not found: {python_path}")
        return False

    # Run tests
    runner = MCPTestRunner(str(server_path), str(python_path))
    success = runner.run_all_tests()

    # Save report
    # write into the git-ignored test_results/ so a documented test run does
    # not dirty tracked reports/ snapshots (BUG-F)
    reports_dir = mcp_root / "test_results"
    reports_dir.mkdir(exist_ok=True)

    report_file = reports_dir / "step7_integration_tests.json"
    with open(report_file, 'w') as f:
        f.write(runner.generate_report())

    print(f"\n📝 Test report saved to: {report_file}")

    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)