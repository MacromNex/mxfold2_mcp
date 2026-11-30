# MXfold2 MCP

**RNA secondary structure prediction with MXfold2 via Docker**

An MCP (Model Context Protocol) server for MXfold2, which predicts RNA secondary structures by combining deep learning with Turner thermodynamic parameters:
- Predict secondary structures (dot-bracket) and scores from FASTA input
- Choose between the Turner model and MXfold2's neural model variants (Mix, MixC, Zuker)
- Compare models on the same sequences as a background job
- Batch structure prediction with background job tracking

## Quick Start with Docker

### Approach 1: Pull Pre-built Image from GitHub
```bash
docker pull ghcr.io/macromnex/mxfold2_mcp:latest
claude mcp add mxfold2 -- docker run -i --rm --user `id -u`:`id -g` -v `pwd`:`pwd` ghcr.io/macromnex/mxfold2_mcp:latest
```

### Approach 2: Build Docker Image Locally
```bash
git clone https://github.com/MacromNex/mxfold2_mcp.git
cd mxfold2_mcp
docker build -t mxfold2_mcp:latest .
claude mcp add mxfold2 -- docker run -i --rm --user `id -u`:`id -g` -v `pwd`:`pwd` mxfold2_mcp:latest
```

**Note:** Run from your project directory; `` `pwd` `` is mounted so the server can read your inputs and write outputs.
Use absolute paths under that directory for input and output files.

**Docker notes:** CPU-only image (all tools default to `gpu=-1`; MXfold2 is light). MXfold2 and its pretrained `TrainSetAB` parameters are baked in; the upstream CLI is also available as `mxfold2 predict <fasta>` inside the container.

**Requirements:**
- Docker
- Claude Code installed
- Git (to clone the repository, Approach 2 only)

**About the Docker Flags:**
- `-i` — Interactive mode for Claude Code
- `--rm` — Automatically remove container after exit
- `` --user `id -u`:`id -g` `` — Runs the container as your current user, so output files are owned by you (not root)
- `-v` — Mounts your project directory so the container can access your data

---

## Verify Installation

After adding the MCP server, you can verify it's working:

```bash
# List registered MCP servers
claude mcp list

# You should see 'mxfold2' in the output
```

In Claude Code, you can now use all 11 MXfold2 tools:
- `predict_rna_structure` — Predict RNA secondary structures using MXfold2 models
- `analyze_thermodynamics` — Analyze RNA structures using Turner thermodynamic parameters
- `run_training_demo` — Run an MXfold2 model training demonstration
- `submit_model_comparison` — Submit model comparison for background processing
- `submit_batch_structure_prediction` — Submit batch RNA structure prediction for multiple input files
- `submit_large_dataset_analysis` — Submit large dataset analysis for background processing
- `get_job_status` — Get the status of a submitted job
- `get_job_result` — Get the results of a completed job
- `get_job_log` — Get log output from a running or completed job
- `cancel_job` — Cancel a running job
- `list_jobs` — List all submitted jobs

---

## Next Steps

- **Detailed documentation**: See [detail.md](detail.md) for comprehensive guides on:
  - Local conda environment setup (alternative to Docker)
  - Standalone scripts (structure prediction, model comparison, thermodynamic analysis, training demo)
  - Full tool reference (sync, submit, and job management tools)
  - Worked examples, demo data, and configuration files
  - Gemini CLI setup, development notes, and references

---

## Usage Examples

Once registered, you can use the MXfold2 tools directly in Claude Code. Here are some common workflows:

### Example 1: Structure Prediction

```
I have RNA sequences in /path/to/rna.fa. Can you use predict_rna_structure with the Turner model to predict their secondary structures and save the results to /path/to/results/structures.json?
```

### Example 2: Inspect a Predicted Structure

```
Can you use predict_rna_structure with the Turner model on /path/to/trna.fa and describe the stems and loops in the predicted dot-bracket structure, including whether it shows a cloverleaf fold?
```

### Example 3: Background Batch Prediction

```
I have a large FASTA file at /path/to/many_rnas.fa. Can you submit it with submit_batch_structure_prediction using the Turner model, track it with get_job_status, and summarize the predicted structures from get_job_result?
```

---

## Troubleshooting

**Docker not found?**
```bash
docker --version  # Install Docker if missing
```

**Claude Code not found?**
```bash
# Install Claude Code
npm install -g @anthropic-ai/claude-code
```

**Neural model (Mix, MixC, Zuker) results differ from published MXfold2?**
- Known bug: the MCP tools do not load the pretrained `TrainSetAB` weights, so the neural models run untrained. Use `model="Turner"` (unaffected), or run the upstream CLI `mxfold2 predict <fasta>` inside the container for the pretrained model

**`analyze_thermodynamics` returns fully unpaired structures with MFE 0?**
- In local testing this tool produced no base pairs for any sequence. Use `predict_rna_structure` with the Turner model instead

**`submit_batch_structure_prediction` processed only one file?**
- By design it processes only the first entry of `input_files`; submit one job per file. Do not pass `output_dir` (it duplicates `--output`); fetch results with `get_job_result`

---

## License

Based on [MXfold2](https://github.com/mxfold/mxfold2), released under the MIT License (Copyright (c) 2019 satoken).

**Reference:** Sato K, Akiyama M, Sakakibara Y. RNA secondary structure prediction using deep learning with thermodynamic integration. Nature Communications. 2021.
