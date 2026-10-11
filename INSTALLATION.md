# MXfold2 MCP Server Installation Guide

## Overview

This guide provides step-by-step instructions for installing and configuring the MXfold2 MCP server with Claude Code and other MCP-compatible clients.

## Prerequisites

- Python 3.10+
- Claude Code CLI or MCP-compatible client
- Git (for cloning dependencies)

## Quick Start

### 1. Verify Server Installation

```bash
# Navigate to MCP directory
cd /path/to/mxfold2_mcp

# Test server starts
./env/bin/python src/server.py --help
```

You should see the FastMCP startup banner with "Server name: mxfold2".

### 2. Register with Claude Code

```bash
# Get absolute paths
MCP_DIR=$(pwd)
PYTHON_PATH="$MCP_DIR/env/bin/python3.10"
SERVER_PATH="$MCP_DIR/src/server.py"

# Register the server
claude mcp add mxfold2 -- "$PYTHON_PATH" "$SERVER_PATH"
```

### 3. Verify Installation

```bash
# Check server is registered
claude mcp list

# Should show:
# mxfold2: /path/to/env/bin/python3.10 /path/to/src/server.py
```

### 4. Test the Installation

Start Claude Code and test:

```
User: "What tools are available from the mxfold2 server?"
```

Expected response: List of 11 tools including job management and RNA analysis tools.

## Detailed Installation

### For Claude Code

#### Method 1: Automatic Registration (fastmcp)

```bash
cd /path/to/mxfold2_mcp
# --with loguru is required: the server imports loguru at runtime and the
# uv-based launcher fastmcp generates only bundles fastmcp by default.
mamba run -p ./env fastmcp install claude-code src/server.py --name mxfold2 --with loguru
```

#### Method 2: Manual Registration

```bash
# Ensure you're in the MCP directory
cd /path/to/mxfold2_mcp

# Register using absolute paths
claude mcp add mxfold2 -- "$(pwd)/env/bin/python3.10" "$(pwd)/src/server.py"

# Verify
claude mcp list | grep mxfold2
```

#### Troubleshooting Claude Code Installation

**Issue: Command not found**
```bash
# Check Claude Code is installed
which claude
# If not found, install Claude Code CLI
```

**Issue: Server registration fails**
```bash
# Check paths are correct
ls -la "$(pwd)/env/bin/python3.10"
ls -la "$(pwd)/src/server.py"

# Test server manually
./env/bin/python src/server.py --help
```

**Issue: Tools not appearing**
```bash
# Remove and re-add server
claude mcp remove mxfold2
claude mcp add mxfold2 -- "$(pwd)/env/bin/python3.10" "$(pwd)/src/server.py"

# Check Claude Code logs (if available)
```

### For Gemini CLI

#### 1. Locate Configuration File

```bash
# Create config directory if it doesn't exist
mkdir -p ~/.gemini
```

#### 2. Update Configuration

Add to `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "mxfold2": {
      "command": "/absolute/path/to/mxfold2_mcp/env/bin/python3.10",
      "args": ["/absolute/path/to/mxfold2_mcp/src/server.py"],
      "env": {
        "PYTHONPATH": "/absolute/path/to/mxfold2_mcp"
      }
    }
  }
}
```

**Replace `/absolute/path/to/mxfold2_mcp` with your actual path!**

#### 3. Test Gemini Installation

```bash
# Start Gemini CLI
gemini

# Test in Gemini
> What tools do you have access to from mxfold2?
```

### For Other MCP Clients

The server follows the standard MCP protocol. For any MCP-compatible client:

1. **Command**: `/path/to/mxfold2_mcp/env/bin/python3.10`
2. **Arguments**: `["/path/to/mxfold2_mcp/src/server.py"]`
3. **Working Directory**: `/path/to/mxfold2_mcp`
4. **Environment**: Set `PYTHONPATH` to include the MCP directory

## Configuration Options

### Environment Variables

```bash
# Optional: Set custom job directory
export MCP_JOBS_DIR="/path/to/custom/jobs"

# Optional: Set custom log level
export MCP_LOG_LEVEL="DEBUG"  # DEBUG, INFO, WARNING, ERROR

# Optional: wall-clock limit for one background job, in seconds
# (default 3600; 0 disables the limit)
export MXFOLD2_JOB_TIMEOUT="3600"
```

### Server Configuration

Edit `src/server.py` to modify:

- **Server name**: Change `mcp = FastMCP("mxfold2")`
- **Job timeout**: `JobManager.DEFAULT_TIMEOUT` in `src/jobs/manager.py`
  (seconds; override per run with the `MXFOLD2_JOB_TIMEOUT` environment variable,
  `0` disables the limit). The synchronous tools use
  `_run_script_sync(..., timeout=...)` in `src/server.py`.
- **Default parameters**: Update DEFAULT_CONFIG in scripts

## Testing Your Installation

### Basic Functionality Test

```bash
cd /path/to/mxfold2_mcp
./env/bin/python tests/run_integration_tests.py
```

Expected output: All tests should pass with 100% success rate.

### Deployment Readiness Test

```bash
./env/bin/python tests/test_deployment_readiness.py
```

Expected output: "Ready for Deployment: ✅ YES" with 100% readiness score.

### Manual Testing

Use these prompts in your MCP client:

#### 1. Tool Discovery
```
"What tools are available from mxfold2? List them with descriptions."
```

#### 2. Sync Tool Test
```
"Use predict_rna_structure on examples/data/sample_rna.fa with Turner model"
```

#### 3. Job Submission Test
```
"Submit a model comparison job for examples/data/sample_rna.fa comparing Turner and Mix models"
```

#### 4. Job Management Test
```
"List all jobs and show me the status of the most recent one"
```

## Installing MXfold2 (Optional)

For full functionality, install the actual MXfold2 package:

```bash
# Clone and install MXfold2 into the legacy Python 3.7 environment
git clone https://github.com/mxfold/mxfold2.git repo/mxfold2
mamba run -p ./env_py37 pip install -e repo/mxfold2

# Test installation
mamba run -p ./env_py37 python -c "import mxfold2; print('MXfold2 installed successfully')"
```

## Uninstalling

### Remove from Claude Code

```bash
claude mcp remove mxfold2
claude mcp list  # Verify removal
```

### Remove from Gemini CLI

Edit `~/.gemini/settings.json` and remove the `mxfold2` entry from `mcpServers`.

### Complete Removal

```bash
# Remove the entire MCP directory
rm -rf /path/to/mxfold2_mcp
```

## Troubleshooting

### Common Issues

#### 1. "ModuleNotFoundError: No module named 'fastmcp'"

```bash
# Install fastmcp in the environment
./env/bin/pip install -r requirements.txt   # pinned (fastmcp 4.1.0, loguru 0.7.3)
```

#### 2. "Permission denied" errors

```bash
# Fix permissions
chmod +x env/bin/python3.10
chmod +r src/server.py
chmod -R u+w jobs/
```

#### 3. "Server not responding"

```bash
# Test server manually
./env/bin/python src/server.py --help

# The server uses the stdio transport (no TCP port); if it seems wedged,
# inspect running processes instead of looking for a listening port
ps -ef | grep -F "src/server.py" | grep -v grep
```

#### 4. "Tools not found"

```bash
# Verify tool count
./env/bin/python -c "
import sys; sys.path.insert(0, 'src')
with open('src/server.py') as f:
    content = f.read()
import re
print(f'Found {len(re.findall(r\"@mcp.tool\", content))} tools')
"
```

#### 5. Jobs fail with import errors

This is expected if MXfold2 isn't installed. The server will provide helpful error messages with installation instructions.

#### 6. GPU acceleration (`--gpu`)

`--gpu N` needs a CUDA-capable NVIDIA device. Without one the scripts fail fast
instead of silently falling back to CPU:

```bash
mamba run -p ./env_py37 python scripts/rna_structure_prediction.py \
  --input examples/data/test_short.fa --output results/gpu.json --model MixC --gpu 0
# ❌ Error: GPU 0 requested but CUDA is not available on this host
```

Check what torch can actually see (the `+cu102` suffix only means the wheel was
*built* with CUDA support — it does not imply a usable device):

```bash
mamba run -p ./env_py37 python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.device_count())"
# torch 1.9.0+cu102 10.2 False 0
```

> **Pending verification (GPU host required).** On machines without an NVIDIA
> GPU the `--gpu` branch is covered only by the stubbed L2 test
> `tests/test_gpu_path_stub.py` (it asserts the model is asked to move to
> `cuda:0`). To close this out, run the command below on a host with a working
> CUDA device and confirm it exits 0 without the "CUDA is not available" error:
>
> ```bash
> mamba run -p ./env_py37 python scripts/rna_structure_prediction.py \
>   --input examples/data/test_short.fa --output results/gpu.json --model MixC --gpu 0
> ```

### Debug Mode

For debugging, start the server with verbose logging:

```bash
# Set debug environment
export MCP_LOG_LEVEL=DEBUG

# Run integration tests with debug
./env/bin/python tests/test_deployment_readiness.py
```

### Getting Help

1. **Check logs**: Look in `logs/` directory for server logs
2. **Check job logs**: Look in `jobs/[job_id]/job.log` for job-specific logs
3. **Run tests**: Use the provided test scripts to identify issues
4. **Verify paths**: Ensure all absolute paths are correct

## Advanced Configuration

### Custom Job Directory

```bash
# Create a custom job directory (any writable path; $HOME is a safe default)
mkdir -p "$HOME/mxfold2-jobs"

# Set environment variable
export MCP_JOBS_DIR="$HOME/mxfold2-jobs"

# Test
./env/bin/python -c "
import sys; sys.path.insert(0, 'src/jobs')
from manager import job_manager
print(f'Jobs directory: {job_manager.jobs_dir}')
"
```

### Resource Limits

Background jobs already have a wall-clock limit: `JobManager.DEFAULT_TIMEOUT`
(3600 s) in `src/jobs/manager.py`, overridable per run with the
`MXFOLD2_JOB_TIMEOUT` environment variable (`0` disables it). When the limit
expires the worker is killed and the job is marked failed with
`Job timed out after Ns`.

Synchronous tools are bounded separately by `_run_script_sync(..., timeout=...)`
in `src/server.py`.

### Custom Models

Adding a name to `VALID_MODELS` in a script only lets the CLI accept it; the
model must also be implemented by mxfold2's `Predict.build_model()` (it raises
`not implemented` for anything it does not know). Add the hyper-parameters /
checkpoint there first, then extend the list:

```python
VALID_MODELS = ["Turner", "Mix", "MixC", "Zuker", "ZukerC", "ZukerL", "ZukerS", "CustomModel"]
```

## Production Deployment

### Security Considerations

1. **Isolate environment**: Run in a separate Python environment
2. **Limit resources**: Add memory and CPU limits
3. **Monitor jobs**: Set up monitoring for the jobs directory
4. **Log rotation**: Configure log rotation for production

### Performance Tuning

1. **Job concurrency**: already concurrent - `JobManager._start_job` runs each
   submitted job in its own background thread (verified: two 3 s jobs overlap
   exactly). Bound it with `MXFOLD2_JOB_TIMEOUT` rather than adding more workers
   blindly.
2. **Memory limits**: not implemented - add cgroup/ulimit bounds if needed.
3. **Cleanup**: use `scripts/cleanup_jobs.py` (dry-run by default; see the
   README's Job Issues section).

### Monitoring

Monitor these metrics in production:

- **Job success rate**: Track successful vs failed jobs
- **Execution times**: Monitor job execution duration
- **Disk usage**: Monitor jobs directory growth
- **Memory usage**: Track server memory consumption

## Support

For issues with:
- **MCP Protocol**: Check FastMCP documentation
- **Claude Code**: Check Claude Code documentation
- **MXfold2**: Check MXfold2 repository
- **This Server**: Check test files and logs in the installation directory