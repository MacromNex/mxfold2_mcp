# MCP Integration Test Prompts

This file contains test prompts to validate the MXfold2 MCP server integration with Claude Code.

## Tool Discovery Tests

### Prompt 1: List All Tools
"What MCP tools are available from the mxfold2 server? Give me a brief description of each tool and categorize them by functionality."

**Expected Response:**
- Job Management Tools (5): get_job_status, get_job_result, get_job_log, cancel_job, list_jobs
- Sync Tools (3): predict_rna_structure, analyze_thermodynamics, run_training_demo
- Submit Tools (3): submit_model_comparison, submit_batch_structure_prediction, submit_large_dataset_analysis

### Prompt 2: Tool Details
"Explain how to use the predict_rna_structure tool, including all parameters and what it returns."

**Expected Response:**
- Function signature with all parameters
- Description of each parameter
- Return value structure
- Example usage

## Sync Tool Tests

### Prompt 3: Basic RNA Structure Prediction
"Use the predict_rna_structure tool to analyze the RNA sequence in examples/data/sample_rna.fa using the Turner model."

**Expected Response:**
- Tool execution within 30 seconds
- JSON structure with prediction results
- Status: "success"
- Predicted secondary structure information

### Prompt 4: Thermodynamic Analysis
"Run thermodynamic analysis on examples/data/test_short.fa with detailed analysis enabled."

**Expected Response:**
- Tool execution within 30 seconds
- Thermodynamic parameters and energy calculations
- Detailed structural features (if available)

### Prompt 5: Training Demo
"Execute the training demo in a new directory called 'results/test_demo' using the Mix model for 2 epochs."

**Expected Response:**
- Demo execution
- Training metrics (if available)
- Model files created in specified directory

### Prompt 6: Error Handling - Invalid File
"Try to run predict_rna_structure with a non-existent file '/tmp/nonexistent.fa'"

**Expected Response:**
- Status: "error"
- Clear error message about file not found
- No crash or undefined behavior

### Prompt 7: Error Handling - Invalid Parameters
"Run analyze_thermodynamics with gpu=999 (invalid GPU ID) on examples/data/sample_rna.fa"

**Expected Response:**
- Either graceful fallback to CPU or appropriate error message
- Tool should not crash

## Submit API Tests

### Prompt 8: Submit Model Comparison
"Submit a model comparison job for examples/data/sample_rna.fa comparing Turner and Mix models."

**Expected Response:**
```json
{
  "status": "submitted",
  "job_id": "abc12345",
  "message": "Job submitted. Use get_job_status('abc12345') to check progress."
}
```

### Prompt 9: Check Job Status
"Check the status of job [job_id_from_previous]"

**Expected Response:**
```json
{
  "job_id": "abc12345",
  "job_name": "model_comparison_2_models",
  "status": "pending|running|completed|failed",
  "submitted_at": "2025-12-24T...",
  "started_at": "2025-12-24T..." (if started)
}
```

### Prompt 10: Get Job Logs
"Show me the logs for job [job_id]"

**Expected Response:**
```json
{
  "status": "success",
  "job_id": "abc12345",
  "log_lines": ["...", "..."],
  "total_lines": N
}
```

### Prompt 11: List All Jobs
"List all submitted jobs and their current status"

**Expected Response:**
```json
{
  "status": "success",
  "jobs": [
    {"job_id": "...", "job_name": "...", "status": "...", "submitted_at": "..."},
    ...
  ],
  "total": N
}
```

### Prompt 12: Submit Batch Processing
"Submit batch structure prediction for both examples/data/sample_rna.fa and examples/data/test_short.fa using the Turner model."

**Expected Response:**
- Job submission confirmation
- Batch job ID for tracking

### Prompt 13: Submit Large Dataset Analysis
"Submit a large dataset analysis for examples/data/sample_rna.fa using thermodynamic analysis type."

**Expected Response:**
- Job submission confirmation
- Appropriate job name assigned

## End-to-End Scenarios

### Prompt 14: Complete RNA Analysis Workflow
"I want to analyze the RNA sequence in examples/data/sample_rna.fa. Please:
1. First predict its secondary structure using the Turner model
2. Then perform thermodynamic analysis
3. Finally submit a model comparison job to compare Turner vs Mix models
4. Check the status of the comparison job"

**Expected Response:**
- Step-by-step execution of all 4 tasks
- Sync tools complete immediately
- Submit job returns job_id
- Status check shows job details

### Prompt 15: Error Recovery Workflow
"Submit a model comparison job for examples/data/sample_rna.fa. If anything goes wrong, show me the error log and suggest what might be the issue."

**Expected Response:**
- Job submission attempt
- If failure: error log analysis
- Suggested troubleshooting steps

### Prompt 16: Job Management Workflow
"Submit any long-running job, then immediately:
1. List all jobs to see it in the queue
2. Get its current status
3. Attempt to cancel it
4. Verify the cancellation worked"

**Expected Response:**
- Job submission
- Job appears in list
- Status shows "pending" or "running"
- Cancellation success message
- Updated status shows "cancelled"

## Performance Tests

### Prompt 17: Multiple Sync Operations
"Run these three operations in parallel:
- predict_rna_structure on examples/data/sample_rna.fa
- analyze_thermodynamics on examples/data/test_short.fa
- run_training_demo in results/parallel_test with 1 epoch"

**Expected Response:**
- All three operations should complete
- Each returns appropriate success status
- No interference between operations

### Prompt 18: Mixed Sync and Async
"Start with predict_rna_structure on examples/data/sample_rna.fa, then immediately submit a model comparison job for the same file, and while that's running, do thermodynamic analysis on examples/data/test_short.fa"

**Expected Response:**
- Sync operation completes first
- Async job submitted and tracked
- Another sync operation completes
- Async job status can be monitored

## Edge Cases

### Prompt 19: Empty or Minimal Input
"Try to run predict_rna_structure on examples/data/test_short.fa (which should be a very short sequence)"

**Expected Response:**
- Either successful prediction for short sequence
- Or appropriate handling of edge case with informative message

### Prompt 20: Resource Limits
"Submit 3 model comparison jobs simultaneously and monitor their status"

**Expected Response:**
- All jobs should be accepted
- Jobs should queue/process appropriately
- No system overload or crashes

## Validation Criteria

For each test prompt, verify:
- ✅ Tool executes without errors
- ✅ Returns structured JSON response
- ✅ Status field indicates success/error appropriately
- ✅ Error messages are informative when applicable
- ✅ File paths are resolved correctly
- ✅ Job IDs are valid and trackable
- ✅ Async jobs can be monitored through completion
- ✅ No server crashes or undefined behavior
- ✅ Response times are reasonable (sync < 30s for test data)

## Notes

- Run tests in order when dependencies exist (e.g., submit job before checking status)
- Save job IDs from submit operations to use in subsequent status/log checks
- Test with actual files in examples/data/ directory
- Monitor job directory (`jobs/`) for proper file creation
- Check that cleanup occurs after job completion