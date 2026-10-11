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

Every shipped config contains only keys that the corresponding script actually
honours; anything else would be silently ignored.

### Honoured keys

| Config | Keys |
|---|---|
| `default_config.json` | `gpu`, `seed`, `verbose` (the keys every script accepts) |
| `rna_structure_prediction_config.json` | `model`, `gpu`, `seed`, `max_helix_length`, `use_constraint`, `verbose` |
| `model_comparison_config.json` | `models`, `gpu`, `seed`, `verbose` |
| `thermodynamic_analysis_config.json` | `model`, `param`, `gpu`, `seed`, `detailed_analysis`, `verbose` |
| `model_training_demo_config.json` | `model_type`, `epochs`, `create_demo_data`, `verbose` |

Keys starting with `_` (`_description`, `_note`) are documentation only and are
ignored by the scripts.

### Examples

Basic RNA prediction:

```json
{
  "model": "Turner",
  "gpu": -1,
  "seed": 0,
  "max_helix_length": 30,
  "use_constraint": false,
  "verbose": true
}
```

Model comparison:

```json
{
  "models": ["Turner", "Mix", "MixC"],
  "gpu": -1,
  "seed": 0,
  "verbose": true
}
```

Thermodynamic analysis:

```json
{
  "model": "Turner",
  "param": "",
  "detailed_analysis": true,
  "verbose": true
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