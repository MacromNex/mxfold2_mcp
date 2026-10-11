# Configuration Files

This directory contains JSON configuration files for all MCP scripts.

## Configuration Files

| File | Script | Description |
|------|--------|-------------|
| `default_config.json` | All | Global defaults and common settings |
| `rna_structure_prediction_config.json` | `rna_structure_prediction.py` | RNA structure prediction settings |
| `model_comparison_config.json` | `model_comparison.py` | Model comparison parameters |
| `thermodynamic_analysis_config.json` | `thermodynamic_analysis.py` | Thermodynamic analysis options |
| `model_training_demo_config.json` | `model_training_demo.py` | Training demo configuration |

## Usage

### Command Line
```bash
mamba run -p ./env_py37 python scripts/SCRIPT_NAME.py --config configs/CONFIG_FILE.json
```

### Programmatic
```python
import json
from scripts.rna_structure_prediction import run_rna_structure_prediction

# Load config
with open('configs/rna_structure_prediction_config.json') as f:
    config = json.load(f)

# Override specific parameters
config['model'] = 'MixC'
config['verbose'] = False

# Run with config
result = run_rna_structure_prediction('input.fa', config=config)
```

## Configuration Structure

### Common Sections
- `_description`: Human-readable description
- `_source`: Original use case script
- `examples`: Usage examples with sample inputs/outputs

### Parameter Sections
- Global settings (gpu, verbose, seed)
- Model-specific parameters
- Output formatting options
- Processing parameters

## Examples

### Basic RNA Prediction
```json
{
  "model": "Turner",
  "gpu": -1,
  "verbose": true,
  "output": {
    "format": "json",
    "include_metadata": true
  }
}
```

### Model Comparison
```json
{
  "models": ["Turner", "Mix", "MixC"],
  "gpu": -1,
  "output": {
    "format": "csv",
    "include_timing": true
  }
}
```

### Thermodynamic Analysis
```json
{
  "model": "Turner",
  "detailed_analysis": true,
  "analysis": {
    "calculate_gc_content": true,
    "analyze_structure_features": true
  }
}
```

## Parameter Override

CLI arguments always override config file values:
```bash
# Config specifies model: "Turner", but CLI overrides to "Mix"
mamba run -p ./env_py37 python scripts/rna_structure_prediction.py --config config.json --model Mix
```

## Validation

Configs are validated by `lib.utils.load_config()` when loaded:
- the file must exist, be valid JSON, and its top level must be a JSON object;
- `model` / `model_type` / `models` must name models the script supports;
- `gpu`, `seed` and `epochs` must be integers.

An invalid config stops the run with exit status 2 and a specific message, e.g.
`❌ Invalid config: invalid \`model\` 'Bogus'; expected one of Turner, Mix, MixC, ...`.

Note: only **top-level** keys are consumed by the scripts. Nested "sections" in
the shipped templates (`output`, `analysis`, `model_parameters`,
`comparison_sets`, `structural_features`, `training_parameters`, `demo_data`) are
documentation of intent and are currently ignored.

## Tips

1. **Start with defaults**: Use `default_config.json` as a template
2. **Override minimally**: Only specify parameters that differ from defaults
3. **Use examples**: Provided examples show common usage patterns
4. **Test configs**: Validate configurations with small test datasets first