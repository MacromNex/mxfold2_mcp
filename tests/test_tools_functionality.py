#!/usr/bin/env python3
"""Test MCP tools functionality."""

import sys
import json
from pathlib import Path

# Add paths for imports
script_dir = Path(__file__).parent
mcp_root = script_dir.parent
sys.path.insert(0, str(mcp_root / "src"))
sys.path.insert(0, str(mcp_root / "scripts"))

def test_sync_tools():
    """Test synchronous tools."""
    print("🧪 Testing Sync Tools")
    print("=" * 40)

    # Test 1: RNA Structure Prediction
    print("1. Testing RNA Structure Prediction...")
    try:
        # Exercise the MCP tool, not the script in-process: the script needs
        # mxfold2 from env_py37, which the server env does not have (BUG-Q).
        from server import predict_rna_structure

        input_file = mcp_root / "examples" / "data" / "sample_rna.fa"
        output_file = mcp_root / "test_results" / "test_prediction.json"
        output_file.parent.mkdir(exist_ok=True)

        result = predict_rna_structure(
            input_file=str(input_file),
            output_file=str(output_file),
            model="Turner",
            gpu=-1,
            verbose=False
        )

        preds = result.get("predictions") or []
        if result.get("status") == "success" and preds and all(
                {"sequence_id", "sequence", "structure", "score"} <= set(p) for p in preds):
            print("   ✅ RNA Structure Prediction PASSED")
            print(f"     Sequences processed: {len(preds)}")
            print(f"     Output saved to: {result.get('output_file', 'N/A')}")
        else:
            print(f"   ❌ RNA Structure Prediction FAILED: status={result.get('status')!r} "
                  f"predictions={len(preds)} error={result.get('error')!r}")
            return False

    except ImportError as e:
        print(f"   ⚠️  Import error: {e}")
        return False
    except Exception as e:
        print(f"   ❌ RNA Structure Prediction FAILED: {e}")
        return False

    # Test 2: Thermodynamic Analysis
    print("2. Testing Thermodynamic Analysis...")
    try:
        from server import analyze_thermodynamics

        input_file = mcp_root / "examples" / "data" / "test_short.fa"
        output_file = mcp_root / "test_results" / "test_thermo.json"

        result = analyze_thermodynamics(
            input_file=str(input_file),
            output_file=str(output_file),
            detailed_analysis=True,
            gpu=-1,
            verbose=False
        )

        analyses = result.get("analyses") or []
        ok = result.get("status") == "success" and analyses and all(
            isinstance(a.get("structural_features"), dict) and "base_pairs" in a["structural_features"]
            for a in analyses)
        if ok:
            print("   ✅ Thermodynamic Analysis PASSED")
            print(f"     Sequences analysed: {len(analyses)}")
        else:
            print(f"   ❌ Thermodynamic Analysis FAILED: status={result.get('status')!r} "
                  f"analyses={len(analyses)} error={result.get('error')!r}")
            return False

    except ImportError as e:
        print(f"   ⚠️  Import error: {e}")
        return False
    except Exception as e:
        print(f"   ❌ Thermodynamic Analysis FAILED: {e}")
        return False

    # Test 3: Training Demo
    print("3. Testing Training Demo...")
    try:
        from server import run_training_demo

        output_dir = mcp_root / "test_results" / "test_demo"

        result = run_training_demo(
            output_dir=str(output_dir),
            model_type="Mix",
            epochs=1,  # Quick test
            create_demo_data=True,
            verbose=False
        )

        training = result.get("training_result") or {}
        if result.get("status") == "success" and training.get("model_type"):
            print("   ✅ Training Demo PASSED")
            print(f"     Demo completed in: {result.get('output_dir', 'N/A')}")
        else:
            print(f"   ❌ Training Demo FAILED: status={result.get('status')!r} "
                  f"training_result={training!r} error={result.get('error')!r}")
            return False

    except ImportError as e:
        print(f"   ⚠️  Import error: {e}")
        return False
    except Exception as e:
        print(f"   ❌ Training Demo FAILED: {e}")
        return False

    print("   🎉 All sync tools tests PASSED!")
    return True

def test_job_manager():
    """Test job management functionality."""
    print("\\n🧪 Testing Job Manager")
    print("=" * 40)

    try:
        from jobs.manager import job_manager

        # Test 1: List jobs
        print("1. Testing list_jobs...")
        result = job_manager.list_jobs()
        if result.get("status") == "success":
            print(f"   ✅ Found {result.get('total', 0)} jobs")
        else:
            print(f"   ❌ list_jobs failed: {result}")
            return False

        # Test 2: Submit a test job (this will actually run)
        print("2. Testing job submission...")
        script_path = str(mcp_root / "scripts" / "rna_structure_prediction.py")

        submit_result = job_manager.submit_job(
            script_path=script_path,
            args={
                "input": str(mcp_root / "examples" / "data" / "test_short.fa"),
                "model": "Turner",
                "gpu": -1
            },
            job_name="test_job"
        )

        if submit_result.get("status") == "submitted":
            job_id = submit_result.get("job_id")
            print(f"   ✅ Job submitted with ID: {job_id}")

            # Test 3: Check job status
            print("3. Testing get_job_status...")
            import time
            time.sleep(1)  # Brief wait

            status_result = job_manager.get_job_status(job_id)
            if "status" in status_result:
                print(f"   ✅ Job status: {status_result.get('status')}")
            else:
                print(f"   ❌ get_job_status failed: {status_result}")
                return False

            # Test 4: Get job logs (even if empty)
            print("4. Testing get_job_log...")
            log_result = job_manager.get_job_log(job_id, tail=10)
            if log_result.get("status") == "success":
                print(f"   ✅ Retrieved {log_result.get('total_lines', 0)} log lines")
            else:
                print(f"   ⚠️  Log retrieval: {log_result.get('error', 'Unknown error')}")

        else:
            print(f"   ❌ Job submission failed: {submit_result}")
            return False

        print("   🎉 Job manager tests PASSED!")
        return True

    except Exception as e:
        print(f"   ❌ Job manager test FAILED: {e}")
        return False

def test_mcp_server_integration():
    """Test MCP server integration."""
    print("\\n🧪 Testing MCP Server Integration")
    print("=" * 40)

    try:
        # Import the server
        from server import (
            get_job_status, get_job_result, get_job_log,
            cancel_job, list_jobs,
            predict_rna_structure, analyze_thermodynamics, run_training_demo
        )

        print("1. Testing tool imports...")
        print("   ✅ All MCP tools imported successfully")

        # Test the MCP server object
        print("2. Testing MCP server object...")
        from server import mcp
        print(f"   ✅ MCP server name: {mcp.name}")

        print("   🎉 MCP server integration tests PASSED!")
        return True

    except ImportError as e:
        print(f"   ❌ Import failed: {e}")
        return False
    except Exception as e:
        print(f"   ❌ MCP server test FAILED: {e}")
        return False

def main():
    """Run all tests."""
    print("🔬 MCP Tools Functionality Tests")
    print("=" * 60)

    # Ensure results directory exists
    results_dir = mcp_root / "results"
    results_dir.mkdir(exist_ok=True)

    tests = [
        ("MCP Server Integration", test_mcp_server_integration),
        ("Job Manager", test_job_manager),
        ("Sync Tools", test_sync_tools),
    ]

    passed = 0
    total = len(tests)

    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                print(f"❌ {test_name} test failed")
        except Exception as e:
            print(f"❌ {test_name} test crashed: {e}")
        print()

    print("=" * 60)
    print("📊 Test Summary")
    print("=" * 60)
    print(f"Total Tests: {total}")
    print(f"Passed: {passed}")
    print(f"Failed: {total - passed}")
    print(f"Success Rate: {passed/total*100:.1f}%")

    success = passed == total
    print(f"Overall Result: {'✅ SUCCESS' if success else '❌ FAILURE'}")

    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)