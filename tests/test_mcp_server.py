#!/usr/bin/env python3
"""
Test script for MXfold2 MCP Server

Basic functionality tests for the MCP tools.
"""

import sys
from pathlib import Path
import json

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

def test_server_import():
    """Test that the MCP server imports correctly."""
    try:
        from server import mcp
        print("✓ MCP server imports successfully")
        return True
    except Exception as e:
        print(f"✗ Failed to import MCP server: {e}")
        return False

def test_job_manager():
    """Test job manager basic functionality."""
    try:
        from jobs.manager import job_manager

        # Test job listing (should work even with no jobs)
        result = job_manager.list_jobs()
        assert result["status"] == "success"
        assert "jobs" in result
        print("✓ Job manager list_jobs works")

        # Test job status for non-existent job
        status = job_manager.get_job_status("nonexistent")
        assert status["status"] == "error"
        print("✓ Job manager handles non-existent jobs")

        return True
    except Exception as e:
        print(f"✗ Job manager test failed: {e}")
        return False

def test_tool_definitions():
    """Test that MCP tools are properly defined."""
    try:
        from server import mcp

        # Test that mcp object exists and has expected structure
        assert hasattr(mcp, 'tool'), "MCP server should have tool decorator"
        print("✓ MCP server has tool decorator")

        # Test that we can access functions defined with @mcp.tool()
        from server import (
            predict_rna_structure,
            analyze_thermodynamics,
            run_training_demo,
            submit_model_comparison,
            get_job_status,
            list_jobs
        )

        print("✓ All expected tool functions are importable")

        # Check function signatures
        import inspect

        # Test sync function signature
        sig = inspect.signature(predict_rna_structure)
        assert 'input_file' in sig.parameters, "predict_rna_structure should have input_file parameter"
        print("✓ predict_rna_structure has correct signature")

        # Test submit function signature
        sig = inspect.signature(submit_model_comparison)
        assert 'input_file' in sig.parameters, "submit_model_comparison should have input_file parameter"
        assert 'job_name' in sig.parameters, "submit_model_comparison should have job_name parameter"
        print("✓ submit_model_comparison has correct signature")

        # Test job management function signature
        sig = inspect.signature(get_job_status)
        assert 'job_id' in sig.parameters, "get_job_status should have job_id parameter"
        print("✓ get_job_status has correct signature")

        return True

    except Exception as e:
        print(f"✗ Tool definition test failed: {e}")
        return False

def main():
    """Run all tests."""
    print("MXfold2 MCP Server Tests")
    print("=" * 40)

    tests = [
        test_server_import,
        test_job_manager,
        test_tool_definitions
    ]

    results = []
    for test_func in tests:
        print(f"\nRunning {test_func.__name__}...")
        try:
            result = test_func()
            results.append(result)
        except Exception as e:
            print(f"✗ {test_func.__name__} failed with exception: {e}")
            results.append(False)

    print("\n" + "=" * 40)
    passed = sum(results)
    total = len(results)

    if passed == total:
        print(f"✅ All {total} tests passed!")
        return 0
    else:
        print(f"❌ {passed}/{total} tests passed")
        return 1

if __name__ == "__main__":
    exit(main())