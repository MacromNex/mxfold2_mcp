#!/bin/bash
# Quick setup script for MXfold2 MCP
# RNA secondary structure prediction with deep learning and thermodynamic integration

set -e
cd "$(dirname "$0")"

echo "Setting up MXfold2 MCP..."

# Create main conda/mamba environment with Python 3.10
(command -v mamba >/dev/null 2>&1 && mamba create -p ./env python=3.10 pip -y) || \
(command -v conda >/dev/null 2>&1 && conda create -p ./env python=3.10 pip -y) || \
(echo "Warning: Neither mamba nor conda found, creating venv instead" && python3 -m venv ./env)

# Install main environment dependencies
./env/bin/pip install loguru click pandas numpy tqdm
./env/bin/pip install --force-reinstall --no-cache-dir fastmcp

# Create Python 3.7 environment for MXfold2
(command -v mamba >/dev/null 2>&1 && mamba env create -p ./env_py37 python=3.7 -y) || \
(command -v conda >/dev/null 2>&1 && conda env create -p ./env_py37 python=3.7 -y) || \
(echo "Warning: Neither mamba nor conda found, creating venv for py37 instead" && python3.7 -m venv ./env_py37)

# Install Python 3.7 environment dependencies
./env_py37/bin/pip install torch==1.9.0 torchvision==0.10.0 numpy==1.21.0 tqdm pybind11

# Install MXfold2 package
if [ -d repo/mxfold2 ]; then
    ./env_py37/bin/pip install -e repo/mxfold2
fi

echo "Setup complete for MXfold2 MCP!"
echo "Run commands with:  mamba run -p ./env python src/server.py"
echo "                    mamba run -p ./env_py37 python scripts/rna_structure_prediction.py --help"
echo "(To use 'mamba activate' instead, initialise your shell first:"
echo "  eval \"\$(mamba shell hook --shell bash)\"  or  mamba shell init)"
