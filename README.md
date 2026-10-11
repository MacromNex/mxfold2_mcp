# MXfold2 MCP

> RNA secondary structure prediction with deep learning and thermodynamic integration via Model Context Protocol (MCP)

## Table of Contents
- [Overview](#overview)
- [Installation](#installation)
- [Local Usage (Scripts)](#local-usage-scripts)
- [MCP Server Installation](#mcp-server-installation)
- [Using with Claude Code](#using-with-claude-code)
- [Using with Gemini CLI](#using-with-gemini-cli)
- [Available Tools](#available-tools)
- [Examples](#examples)
- [Demo Data](#demo-data)
- [Configuration Files](#configuration-files)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [License](#license)
- [Credits](#credits)

## Overview

The MXfold2 MCP provides RNA secondary structure prediction capabilities through both direct script usage and Model Context Protocol (MCP) integration. This tool combines deep learning models with thermodynamic parameters to accurately predict RNA structures, offering both traditional Turner model approaches and modern neural network-based methods.

### Features
- **Deep Learning Integration**: Neural networks (CNN, LSTM, Transformer) with thermodynamic parameters
- **Multiple Model Types**: Turner, Mix, MixC, Zuker variants for different prediction approaches
- **Thermodynamic Foundation**: Turner 2004 parameters for classical RNA folding
- **Flexible Input/Output**: FASTA input, dot-bracket/BPSEQ output, energy scoring
- **Async Job Management**: Background processing for large datasets with job tracking
- **Comprehensive Analysis**: Structure prediction, model comparison, thermodynamic analysis

### Directory Structure
```
./
├── README.md               # This file
├── INSTALLATION.md         # Detailed installation / troubleshooting guide
├── quick_setup.sh          # Creates env/ and env_py37/ from the pinned requirements
├── requirements.txt        # Pinned deps for ./env
├── requirements-legacy.txt # Pinned deps for ./env_py37 (torch 1.9 / py3.7)
├── env/                    # Main conda environment (Python 3.10)
├── env_py37/               # Legacy environment for MXfold2 (Python 3.7)
├── src/
│   ├── server.py           # MCP server
│   └── jobs/               # Job management system
├── scripts/
│   ├── rna_structure_prediction.py     # RNA structure prediction
│   ├── model_comparison.py             # Compare multiple models
│   ├── thermodynamic_analysis.py       # Thermodynamic analysis
│   ├── model_training_demo.py          # Training demonstration
│   ├── cleanup_jobs.py                 # Safe jobs/ cleanup (dry-run default)
│   ├── readme_audit.py                 # Re-checks README against the code
│   └── lib/                            # Shared utilities
├── examples/
│   ├── data/               # Demo FASTA files
│   └── models/             # Pre-trained model files
├── configs/                # Configuration files
├── tests/                  # Test suite (writes reports into test_results/)
├── test_results/           # Generated test reports (git-ignored)
├── repo/                   # Original MXfold2 repository
└── reports/                # Documentation and test reports
```

---

## Installation

### Prerequisites
- Conda or Mamba (mamba recommended for faster installation)
- The examples use `mamba run -p ./env ...` / `mamba run -p ./env_py37 ...`,
  which work without shell initialisation. If you prefer `mamba activate`, run
  `eval "$(mamba shell hook --shell bash)"` first, or `mamba shell init` once.
- Python 3.10+ (for MCP server)
- Python 3.7+ (for MXfold2 compatibility)
- Git (for cloning repositories)

### Quick Setup

The easiest way to set up the environment is using the provided setup script:

```bash
cd mxfold2_mcp
bash quick_setup.sh
```

This will automatically create both the MCP environment (Python 3.10) and the legacy MXfold2 environment (Python 3.7).

### Manual Installation (Alternative)

If you prefer manual installation:

```bash
# Create main MCP environment
mamba create -p ./env python=3.10 pip -y
mamba run -p ./env pip install -r requirements.txt

# Create legacy MXfold2 environment
mamba create -p ./env_py37 python=3.7 -y
mamba run -p ./env_py37 pip install -r requirements-legacy.txt
mamba run -p ./env_py37 pip install -e repo/mxfold2
```

---

## Local Usage (Scripts)

You can use the scripts directly without MCP for local processing.

### Available Scripts

| Script | Description | Example |
|--------|-------------|---------|
| `scripts/rna_structure_prediction.py` | Predict RNA secondary structures | See below |
| `scripts/model_comparison.py` | Compare multiple models on same data | See below |
| `scripts/thermodynamic_analysis.py` | Analyze with Turner parameters | See below |
| `scripts/model_training_demo.py` | Training workflow demonstration | See below |

### Script Examples

#### RNA Structure Prediction

```bash
# Basic prediction with Turner model (legacy env has mxfold2)
mamba run -p ./env_py37 python scripts/rna_structure_prediction.py \
  --input examples/data/sample_rna.fa \
  --output results/prediction.json \
  --model Turner

# Use neural model on GPU 0 (requires a CUDA device; on a CPU-only host this
# exits non-zero rather than silently falling back to CPU)
mamba run -p ./env_py37 python scripts/rna_structure_prediction.py \
  --input examples/data/sample_rna.fa \
  --output results/mix_prediction.json \
  --model Mix \
  --gpu 0
```

**Parameters:**
- `--input, -i`: Path to FASTA file with RNA sequences (required)
- `--output, -o`: Output file path for predictions (default: stdout)
- `--model, -m`: Model type ("Turner", "Mix", "MixC", "Zuker", "ZukerC", "ZukerL", "ZukerS") (default: Turner)
- `--gpu`: GPU device ID (-1 for CPU) (default: -1)
- `--config, -c`: JSON config file (see `configs/`)
- `--verbose, -v`: Enable verbose output

#### Model Comparison

```bash
# Compare multiple models (legacy env has mxfold2)
mamba run -p ./env_py37 python scripts/model_comparison.py \
  --input examples/data/sample_rna.fa \
  --models Turner,Mix,MixC \
  --output results/comparison.csv
```

**Parameters:**
- `--input, -i`: Path to FASTA file with RNA sequences (required)
- `--models, -m`: Comma-separated model names (default: Turner,Mix)
- `--output, -o`: Output file path for comparison results
- `--gpu`: GPU device ID (-1 for CPU) (default: -1)
- `--config, -c`: JSON config file (see `configs/`)
- `--verbose, -v`: Enable verbose output

#### Thermodynamic Analysis

```bash
# Detailed thermodynamic analysis (legacy env has mxfold2)
mamba run -p ./env_py37 python scripts/thermodynamic_analysis.py \
  --input examples/data/sample_rna.fa \
  --output results/analysis.json \
  --detailed
```

**Parameters:**
- `--input, -i`: Path to FASTA file with RNA sequences (required)
- `--output, -o`: Output file path for analysis results
- `--detailed, -d`: Include detailed structural features
- `--gpu`: GPU device ID (-1 for CPU) (default: -1)
- `--config, -c`: JSON config file (see `configs/`)
- `--verbose, -v`: Enable verbose output

#### Training Demo

```bash
# Run training demonstration (legacy env has mxfold2)
mamba run -p ./env_py37 python scripts/model_training_demo.py \
  --output results/training_demo \
  --model Mix \
  --epochs 3
```

**Parameters:**
- `--output, -o`: Directory for training demo outputs (required)
- `--model, -m`: Model type to simulate (default: Mix; choices: Mix, MixC, Zuker, ZukerC)
- `--epochs, -e`: Number of training epochs (default: 3)
- `--no-demo-data`: Skip demo data creation (use an existing dataset)
- `--config, -c`: JSON config file (see `configs/`)
- `--verbose, -v`: Enable verbose output

---

## MCP Server Installation

### Option 1: Using fastmcp (Recommended)

```bash
# Install MCP server for Claude Code
# `--with loguru` is required: the server imports loguru at runtime, and the
# uv-based launcher that fastmcp generates only bundles fastmcp by default.
mamba run -p ./env fastmcp install claude-code src/server.py --name mxfold2 --with loguru
```

### Option 2: Manual Installation for Claude Code

```bash
# Add MCP server to Claude Code
claude mcp add mxfold2 -- $(pwd)/env/bin/python $(pwd)/src/server.py

# Verify installation
claude mcp list
```

### Option 3: Configure in settings.json

Add to `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "mxfold2": {
      "command": "/path/to/mxfold2_mcp/env/bin/python",
      "args": ["/path/to/mxfold2_mcp/src/server.py"]
    }
  }
}
```

---

## Using with Claude Code

After installing the MCP server, you can use it directly in Claude Code.

### Quick Start

```bash
# Start Claude Code
claude
```

### Example Prompts

#### Tool Discovery
```
What tools are available from mxfold2?
```

#### Basic Structure Prediction
```
Use predict_rna_structure with input_file @examples/data/sample_rna.fa and model "Turner"
```

#### Model Comparison
```
Use submit_model_comparison to compare Turner, Mix, and MixC models on @examples/data/sample_rna.fa
```

#### Thermodynamic Analysis
```
Use analyze_thermodynamics with input_file @examples/data/sample_rna.fa and detailed_analysis true
```

#### Job Management
```
Submit model comparison for @examples/data/sample_rna.fa comparing Turner and Mix models
Then check the job status
```

#### Batch Processing
```
Process these files in batch:
- @examples/data/sample_rna.fa
- @examples/data/test_short.fa
```

### Using @ References

In Claude Code, use `@` to reference files and directories:

| Reference | Description |
|-----------|-------------|
| `@examples/data/sample_rna.fa` | Reference a specific FASTA file |
| `@configs/default_config.json` | Reference a config file |
| `@results/` | Reference output directory |

---

## Using with Gemini CLI

### Configuration

Add to `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "mxfold2": {
      "command": "/path/to/mxfold2_mcp/env/bin/python",
      "args": ["/path/to/mxfold2_mcp/src/server.py"]
    }
  }
}
```

### Example Prompts

```bash
# Start Gemini CLI
gemini

# Example prompts (same as Claude Code)
> What tools are available?
> Use predict_rna_structure with file examples/data/sample_rna.fa
```

---

## Available Tools

### Quick Operations (Sync API)

These tools return results immediately (< 10 minutes):

| Tool | Description | Parameters |
|------|-------------|------------|
| `predict_rna_structure` | Predict RNA secondary structures | `input_file`, `model`, `output_file`, `gpu`, `verbose` |
| `analyze_thermodynamics` | RNA thermodynamic analysis | `input_file`, `output_file`, `detailed_analysis`, `gpu`, `verbose` |
| `run_training_demo` | Model training demonstration | `output_dir`, `model_type`, `epochs`, `create_demo_data`, `verbose` |

### Long-Running Tasks (Submit API)

These tools return a job_id for tracking (> 10 minutes):

| Tool | Description | Parameters |
|------|-------------|------------|
| `submit_model_comparison` | Compare multiple models | `input_file`, `models`, `output_dir`, `gpu`, `job_name` |
| `submit_batch_structure_prediction` | Process multiple files | `input_files`, `model`, `output_dir`, `gpu`, `job_name` |
| `submit_large_dataset_analysis` | Analyze large datasets | `input_file`, `analysis_type`, `output_dir`, `gpu`, `job_name` |

### Job Management Tools

| Tool | Description |
|------|-------------|
| `get_job_status` | Check job progress |
| `get_job_result` | Get results when completed |
| `get_job_log` | View execution logs |
| `cancel_job` | Cancel running job |
| `list_jobs` | List all jobs |

---

## Examples

### Example 1: Basic Structure Prediction

**Goal:** Predict RNA secondary structures using the Turner model

**Using Script:**
```bash
mamba run -p ./env_py37 python scripts/rna_structure_prediction.py \
  --input examples/data/sample_rna.fa \
  --output results/example1/prediction.json \
  --model Turner \
  --verbose
```

**Using MCP (in Claude Code):**
```
Use predict_rna_structure to process @examples/data/sample_rna.fa with Turner model and save results to results/example1/prediction.json
```

**Expected Output:**
- JSON file with structure predictions in dot-bracket notation
- MFE energies for each sequence
- Processing metadata and timing information

### Example 2: Model Comparison Analysis

**Goal:** Compare Turner and Mix models on the same sequences

**Using Script:**
```bash
mamba run -p ./env_py37 python scripts/model_comparison.py \
  --input examples/data/sample_rna.fa \
  --models Turner,Mix \
  --output results/example2/comparison.csv \
  --verbose
```

**Using MCP (in Claude Code):**
```
Submit model comparison for @examples/data/sample_rna.fa comparing Turner and Mix models
```

**Expected Output:**
- CSV file with side-by-side model comparisons
- Performance metrics for each model
- Structure differences and energy comparisons

### Example 3: Thermodynamic Analysis

**Goal:** Detailed thermodynamic analysis with structural features

**Using Script:**
```bash
mamba run -p ./env_py37 python scripts/thermodynamic_analysis.py \
  --input examples/data/sample_rna.fa \
  --output results/example3/analysis.json \
  --detailed \
  --verbose
```

**Using MCP (in Claude Code):**
```
Use analyze_thermodynamics on @examples/data/sample_rna.fa with detailed_analysis true
```

**Expected Output:**
- Detailed structural feature analysis (base pairs, stems, loops)
- Energy density calculations
- Summary statistics across all sequences

### Example 4: Batch Processing

**Goal:** Process multiple files simultaneously

**Using Script:**
```bash
mkdir -p results/batch
for f in examples/data/*.fa; do
  mamba run -p ./env_py37 python scripts/rna_structure_prediction.py \
    --input "$f" --output "results/batch/$(basename "$f" .fa).json"
done
```

**Using MCP (in Claude Code):**
```
Submit batch processing for all FASTA files in @examples/data/
```

**Expected Output:**
- One prediction JSON per input file under `results/batch/`
- A per-file success/MFE summary printed to stdout by each run
- (when driven through the MCP tool) job tracking with completion status

---

## Demo Data

The `examples/data/` directory contains sample data for testing:

| File | Description | Use With |
|------|-------------|----------|
| `sample_rna.fa` | Sample RNA sequences including tRNA, rRNA, hairpins | Any prediction tool |
| `test_short.fa` | Short test sequences for quick testing | Any prediction tool |

### Sample Data Details
- **sample_rna.fa**: Contains diverse RNA types for comprehensive testing
- **test_short.fa**: Contains 2 short sequences (`hairpin_test` 12 nt, `simple_stem_loop` 9 nt) for rapid testing

---

## Configuration Files

The `configs/` directory contains configuration templates:

| Config | Description | Parameters |
|--------|-------------|------------|
| `default_config.json` | Global defaults for all scripts | gpu, models, paths, output formats |
| `rna_structure_prediction_config.json` | RNA prediction settings | model selection, output options |
| `model_comparison_config.json` | Model comparison parameters | model lists, comparison metrics |
| `thermodynamic_analysis_config.json` | Thermodynamic analysis options | detailed analysis flags |
| `model_training_demo_config.json` | Training demo configuration | training parameters, demo settings |

### Config Example

```json
{
  "_description": "Configuration for RNA structure prediction",
  "model": "Turner",
  "gpu": -1,
  "output_format": "json",
  "include_metadata": true,
  "examples": {
    "basic": {
      "input": "examples/data/sample_rna.fa",
      "output": "results/prediction.json"
    }
  }
}
```

---

## Troubleshooting

### Environment Issues

**Problem:** Environment not found
```bash
# Recreate environments
mamba create -p ./env python=3.10 -y
mamba create -p ./env_py37 python=3.7 -y
# Follow installation steps above
```

**Problem:** Import errors in legacy environment
```bash
# Verify MXfold2 installation
mamba run -p ./env_py37 python -c "import torch, mxfold2; print('Success')"

# Reinstall if needed
mamba run -p ./env_py37 pip install -e repo/mxfold2
```

**Problem:** FastMCP import errors
```bash
# Reinstall fastmcp in main environment (pinned; see requirements.txt)
mamba run -p ./env pip install --force-reinstall --no-cache-dir fastmcp==4.1.0
```

### MCP Issues

**Problem:** Server not found in Claude Code
```bash
# Check MCP registration
claude mcp list

# Re-add if needed
claude mcp remove mxfold2
claude mcp add mxfold2 -- $(pwd)/env/bin/python $(pwd)/src/server.py
```

**Problem:** Tools not working
```bash
# Test server directly
mamba run -p ./env python -c "
import asyncio
from src.server import mcp
print(sorted(t.name for t in asyncio.run(mcp.list_tools())))
"
```

**Problem:** Wrong environment being used
```bash
# Verify correct Python interpreter
which python  # Should point to ./env/bin/python for MCP server
```

### Script Issues

**Problem:** MXfold2 not found
```bash
# Check MXfold2 installation in legacy environment
mamba run -p ./env_py37 python -c "import mxfold2; print(mxfold2.__file__)"

# Install if missing
mamba run -p ./env_py37 pip install -e repo/mxfold2
```

**Problem:** Model files not found
```bash
# Check model files exist
ls -la examples/models/
# Should show TrainSetAB.conf and TrainSetAB.pth

# Copy from repo if missing
cp repo/mxfold2/mxfold2/models/* examples/models/
```

### Job Issues

**Problem:** Job stuck in pending
```bash
# Check job directory
ls -la jobs/

# View job metadata
cat jobs/<job_id>/metadata.json
```

**Problem:** Job failed
```
Use get_job_log with job_id "<job_id>" and tail 100 to see error details
```

**Problem:** Jobs accumulating on disk
```bash
# Clean old job directories (SAFE: dry-run by default, deletes nothing)
mamba run -p ./env python scripts/cleanup_jobs.py --days 7

# Archive + delete only when you are sure (both --delete and --apply required)
mamba run -p ./env python scripts/cleanup_jobs.py --days 7 --archive --delete --apply
```

---

## Development

### Running Tests

```bash
# Run the integration suite (writes JSON into test_results/)
mamba run -p ./env python tests/run_integration_tests.py

# Run the remaining test scripts
mamba run -p ./env python tests/test_mcp_server.py
mamba run -p ./env python tests/test_tools_functionality.py
mamba run -p ./env python tests/test_deployment_readiness.py
mamba run -p ./env python tests/final_validation_checklist.py
mamba run -p ./env python tests/test_claude_integration.py
```

### Starting Dev Server

```bash
# Run MCP server in dev mode
mamba run -p ./env fastmcp dev inspector src/server.py

# Or drive the MCP Inspector directly (web UI on 127.0.0.1:6274; add --cli for headless)
npx @modelcontextprotocol/inspector $(pwd)/env/bin/python $(pwd)/src/server.py
```

### Performance Monitoring

```bash
# Monitor job processing
tail -f jobs/*/job.log

# Check disk usage
du -sh jobs/ results/
```

### README Audit

`scripts/readme_audit.py` re-checks `README.md` against the implementation: tool
names **and parameter lists** versus `src/server.py`, the Table of Contents,
referenced paths, and every fenced bash block (each classified as runnable or
explicitly skipped with a reason).

```bash
# static checks only (no side effects)
mamba run -p ./env python scripts/readme_audit.py

# also execute the runnable blocks in a fresh shell and write a checklist
mamba run -p ./env python scripts/readme_audit.py --run --out test_results/readme-checklist.md
```

---

## License

This repository is a wrapper around [MXfold2](https://github.com/mxfold/mxfold2), which is
distributed under the MIT License (Copyright (c) 2019 satoken). The upstream license text is
available at <https://github.com/mxfold/mxfold2/blob/master/LICENSE>.

No separate `LICENSE` file is bundled with this wrapper, so keep the upstream attribution and
license terms if you redistribute it.

## Credits

Based on [MXfold2](https://github.com/mxfold/mxfold2) - RNA secondary structure prediction using deep learning with thermodynamic integration.

### References
- Sato K, Akiyama M, Sakakibara Y. RNA secondary structure prediction using deep learning with thermodynamic integration. Nature Communications. 2021.
- Turner DH, Mathews DH. NNDB: the nearest neighbor parameter database for predicting stability of nucleic acid secondary structure. Nucleic Acids Research. 2010.