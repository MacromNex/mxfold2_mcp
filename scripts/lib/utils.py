"""General utilities for MCP scripts.

Common helper functions extracted from use cases.
"""
import time
import os
from pathlib import Path
from typing import Dict, Any, Union, List


def validate_rna_sequence(sequence: str) -> bool:
    """Validate RNA sequence contains only valid nucleotides."""
    valid_nucleotides = set('AUGC')
    return all(c.upper() in valid_nucleotides for c in sequence.strip())


def get_repo_path() -> Path:
    """Get path to the MXfold2 repository."""
    script_dir = Path(__file__).parent.parent.parent
    return script_dir / "repo" / "mxfold2"


def find_pretrained_params() -> Path:
    """Locate mxfold2's bundled trained parameters (TrainSetAB.pth).

    mxfold2 ships them under <site-packages>/mxfold2/models/. The examples also
    keep a copy in examples/models/ for convenience. Older code imported a
    non-existent `mxfold2.default_conf` symbol, so the neural models silently
    ran without trained weights (BUG-D).
    """
    candidates = []
    try:
        import mxfold2  # only importable inside the legacy env
        candidates.append(Path(mxfold2.__file__).resolve().parent / "models" / "TrainSetAB.pth")
    except Exception:
        pass
    # get_repo_path() == <root>/repo/mxfold2, so its grandparent is <root>
    candidates.append(get_repo_path().parent.parent / "examples" / "models" / "TrainSetAB.pth")
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def find_pretrained_conf() -> Path:
    """Locate mxfold2's bundled TrainSetAB.conf (sibling of TrainSetAB.pth)."""
    return find_pretrained_params().with_suffix(".conf")


def prepare_pretrained(requested_model: str, args, conf_path: Path = None) -> Dict[str, Any]:
    """Load mxfold2's official architecture for `requested_model` onto `args`.

    mxfold2 ships TrainSetAB.conf, which fixes the network hyper-parameters
    (num_filters, filter_size, ...), the model type and the checkpoint name.
    Building the net from the scripts' own defaults (num_filters=None -> 96)
    produces a different architecture, so the checkpoint cannot be loaded
    (this was BUG-D). The conf is parsed with mxfold2's own argument parser, so
    every option keeps mxfold2's semantics (repeatable --num-filters, etc.).

    Returns a dict describing what happened; `applied` is True only when the
    bundled checkpoint targets `requested_model` (it is trained for 'MixC').
    """
    conf = Path(conf_path) if conf_path else find_pretrained_conf()
    if not conf.exists():
        return {"applied": False, "message": f"bundled pretrained config not found (looked for {conf})"}

    from argparse import ArgumentParser
    from mxfold2.predict import Predict

    parser = ArgumentParser(fromfile_prefix_chars="@" )
    sub = parser.add_subparsers()
    Predict.add_args(sub)
    ns = parser.parse_args(["predict", "@" + str(conf), str(getattr(args, "input", "input.fa"))])

    if ns.model != requested_model:
        return {
            "applied": False, "conf": conf, "conf_model": ns.model,
            "message": (f"bundled pretrained parameters ({conf.name}) target model "
                        f"'{ns.model}', not '{requested_model}'; prediction runs with "
                        f"untrained weights"),
        }

    for key, value in vars(ns).items():
        if key in ("input", "gpu", "seed", "model", "verbose"):
            continue
        setattr(args, key, value)
    return {
        "applied": True, "conf": conf, "conf_model": ns.model, "param": ns.param,
        "message": f"architecture loaded from {conf.name} (model {ns.model})",
    }


def load_pretrained_for(model, args, info: Dict[str, Any] = None, indent: str = "") -> Dict[str, Any]:
    """Load the checkpoint named by TrainSetAB.conf into `model` (BUG-D).

    Mirrors mxfold2's own Predict.run(): the --param value is resolved relative
    to the conf file when it is not an existing path.
    """
    import torch

    if not info or not info.get("applied"):
        return {"loaded": False,
                "message": indent + (info or {}).get("message", "no bundled pretrained parameters")}

    conf = info["conf"]
    raw = str(getattr(args, "param", "") or "")
    candidates = [Path(raw)] if Path(raw).is_absolute() else [Path(raw), conf.parent / raw]
    target = next((c for c in candidates if c.exists()), None)
    if target is None:
        return {"loaded": False, "message": f"{indent}pretrained parameter file not found ({raw})"}

    state = torch.load(target, map_location="cpu")
    if isinstance(state, dict) and "model_state_dict" in state:
        state = state["model_state_dict"]
    try:
        model.load_state_dict(state)
    except Exception as e:
        first = (str(e).splitlines() or [e.__class__.__name__])[0]
        return {"loaded": False,
                "message": f"{indent}pretrained weights did not match the model: {first}"}
    return {"loaded": True, "message": f"{indent}Loaded pre-trained parameters from {target}"}


def load_config(path, valid_models=None) -> Dict[str, Any]:
    """Load a JSON config and validate it, raising ValueError with a clear message.

    configs/README.md promises that "Required parameters are checked / Valid model
    names are enforced / Parameter types are verified" - previously nothing was
    validated, so a bad config surfaced as a cryptic library error
    (e.g. "exceptions must derive from BaseException").
    """
    import json as _json
    try:
        with open(path) as f:
            cfg = _json.load(f)
    except FileNotFoundError:
        raise ValueError(f"config file not found: {path}")
    except _json.JSONDecodeError as e:
        raise ValueError(f"config file is not valid JSON ({path}): {e}")

    if not isinstance(cfg, dict):
        raise ValueError(f"config must be a JSON object, got {type(cfg).__name__}")

    for key in ("model", "model_type"):
        if key in cfg and valid_models and cfg[key] not in valid_models:
            raise ValueError(
                f"invalid `{key}` {cfg[key]!r}; expected one of {', '.join(valid_models)}")

    if "models" in cfg:
        models = cfg["models"]
        if isinstance(models, str):
            models = [m.strip() for m in models.split(",")]
        if not isinstance(models, list) or not all(isinstance(m, str) for m in models):
            raise ValueError("`models` must be a list of names or a comma-separated string")
        if valid_models:
            bad = [m for m in models if m not in valid_models]
            if bad:
                raise ValueError(
                    f"invalid model(s) in `models`: {', '.join(bad)}; "
                    f"expected one of {', '.join(valid_models)}")

    for key in ("gpu", "seed", "epochs"):
        if key in cfg and not isinstance(cfg[key], int):
            raise ValueError(f"`{key}` must be an integer, got {type(cfg[key]).__name__}")

    return cfg


def check_mxfold2_available() -> Dict[str, Any]:
    """Check if MXfold2 is available and return status."""
    try:
        import mxfold2
        from mxfold2.predict import Predict
        return {
            "available": True,
            "version": getattr(mxfold2, '__version__', 'unknown'),
            "predict_class": Predict
        }
    except ImportError as e:
        return {
            "available": False,
            "error": str(e),
            "suggestion": "Install mxfold2: pip install -e repo/mxfold2"
        }


def create_mxfold2_args(model_type: str = "Turner",
                       input_file: str = None,
                       gpu: int = -1,
                       **kwargs) -> object:
    """
    Create MXfold2 argument namespace.
    Inlined from use case scripts to avoid code duplication.
    """
    class Args:
        def __init__(self):
            self.input = input_file
            self.model = model_type
            self.param = kwargs.get('param', "")
            self.seed = kwargs.get('seed', 0)
            self.gpu = gpu
            self.use_constraint = kwargs.get('use_constraint', False)
            self.result = kwargs.get('result', None)
            self.bpseq = kwargs.get('bpseq', None)
            self.bpp = kwargs.get('bpp', None)

            # Model hyperparameters (defaults from original scripts)
            self.max_helix_length = kwargs.get('max_helix_length', 30)
            self.embed_size = kwargs.get('embed_size', 0)
            self.num_filters = kwargs.get('num_filters', None)
            self.filter_size = kwargs.get('filter_size', None)
            self.pool_size = kwargs.get('pool_size', None)
            self.dilation = kwargs.get('dilation', 0)
            self.num_lstm_layers = kwargs.get('num_lstm_layers', 0)
            self.num_lstm_units = kwargs.get('num_lstm_units', 0)
            self.num_transformer_layers = kwargs.get('num_transformer_layers', 0)
            self.num_transformer_hidden_units = kwargs.get('num_transformer_hidden_units', 2048)
            self.num_transformer_att = kwargs.get('num_transformer_att', 8)
            self.num_hidden_units = kwargs.get('num_hidden_units', None)
            self.num_paired_filters = kwargs.get('num_paired_filters', [])
            self.paired_filter_size = kwargs.get('paired_filter_size', [])
            self.dropout_rate = kwargs.get('dropout_rate', 0.0)
            self.fc_dropout_rate = kwargs.get('fc_dropout_rate', 0.0)
            self.num_att = kwargs.get('num_att', 0)
            self.pair_join = kwargs.get('pair_join', "cat")
            self.no_split_lr = kwargs.get('no_split_lr', False)

    return Args()


def timing_context(operation_name: str):
    """Simple timing context manager."""
    class TimingContext:
        def __init__(self, name):
            self.name = name
            self.start_time = None
            self.elapsed = None

        def __enter__(self):
            self.start_time = time.time()
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            self.elapsed = time.time() - self.start_time

    return TimingContext(operation_name)


def ensure_directory(path: Union[str, Path]) -> Path:
    """Ensure directory exists, create if needed."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_filename(name: str) -> str:
    """Convert name to safe filename."""
    import re
    # Replace invalid characters with underscores
    return re.sub(r'[<>:"/\\|?*]', '_', name)


def get_model_info(model_name: str) -> Dict[str, Any]:
    """Get information about MXfold2 model types."""
    models = {
        "Turner": {
            "type": "thermodynamic",
            "description": "Classical Turner 2004 parameters",
            "neural": False
        },
        "Mix": {
            "type": "hybrid",
            "description": "Neural network with thermodynamic constraints",
            "neural": True
        },
        "MixC": {
            "type": "hybrid",
            "description": "Mix with additional constraints",
            "neural": True
        },
        "Zuker": {
            "type": "thermodynamic",
            "description": "Zuker algorithm variant",
            "neural": False
        }
    }

    return models.get(model_name, {
        "type": "unknown",
        "description": f"Unknown model: {model_name}",
        "neural": None
    })