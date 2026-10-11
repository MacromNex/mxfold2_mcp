#!/usr/bin/env python3
"""
Script: model_comparison.py
Description: Compare multiple MXfold2 models on RNA sequences

Original Use Case: examples/use_case_2_model_comparison.py
Dependencies Removed: Inlined model comparison logic, simplified CSV handling

Usage:
    python scripts/model_comparison.py --input <input_file> --output <output_file>

Example:
    python scripts/model_comparison.py --input examples/data/sample.fa --output results/comparison.csv
"""

# ==============================================================================
# Minimal Imports (only essential packages)
# ==============================================================================
import argparse
from pathlib import Path
from typing import Union, Optional, Dict, Any, List
import json
import time

# Import shared utilities
import sys
sys.path.append(str(Path(__file__).parent))
from lib.io import save_json, save_csv
from lib.utils import check_mxfold2_available, create_mxfold2_args, timing_context, ensure_directory, load_config

# ==============================================================================
# Configuration (extracted from use case)
# ==============================================================================
DEFAULT_CONFIG = {
    "models": ["Turner", "Mix"],
    "gpu": -1,
    "seed": 0,
    "verbose": True,
    "include_timing": True
}

VALID_MODELS = ["Turner", "Mix", "MixC", "Zuker", "ZukerC", "ZukerL", "ZukerS"]

# ==============================================================================
# Core Function (main logic extracted from use case)
# ==============================================================================
def run_model_comparison(
    input_file: Union[str, Path],
    output_file: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Compare multiple MXfold2 models on RNA sequences.

    Args:
        input_file: Path to FASTA file with RNA sequences
        output_file: Path to save comparison results (CSV format)
        config: Configuration dict (uses DEFAULT_CONFIG if not provided)
        **kwargs: Override specific config parameters

    Returns:
        Dict containing:
            - results: List of model results
            - comparison: Detailed comparison data
            - output_file: Path to output file (if saved)
            - metadata: Execution metadata

    Example:
        >>> result = run_model_comparison("input.fa", models=["Turner", "Mix"])
        >>> print(result['results'][0]['model'])
    """
    # Setup
    input_file = Path(input_file)
    config = {**DEFAULT_CONFIG, **(config or {}), **kwargs}

    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    # Validate models
    models = config["models"]
    if isinstance(models, str):
        models = [m.strip() for m in models.split(',')]

    for model in models:
        if model not in VALID_MODELS:
            raise ValueError(f"Invalid model '{model}'. Valid models: {VALID_MODELS}")

    # Check MXfold2 availability
    mxfold2_status = check_mxfold2_available()
    if not mxfold2_status["available"]:
        return {
            "status": "error",
            "error": f"MXfold2 not available: {mxfold2_status['error']}",
            "suggestion": mxfold2_status.get("suggestion", "Install mxfold2")
        }

    # Import MXfold2 (lazy loading)
    try:
        from mxfold2.predict import Predict
        from mxfold2.dataset import FastaDataset
        from torch.utils.data import DataLoader
        import torch
    except ImportError as e:
        return {
            "status": "error",
            "error": f"Failed to import MXfold2 components: {e}"
        }

    # --gpu must not silently degrade to CPU (BUG-AB): fail loudly instead.
    if config["gpu"] >= 0 and not torch.cuda.is_available():
        return {
            "status": "error",
            "error": f"GPU {config['gpu']} requested but CUDA is not available on this host",
        }
    if config["gpu"] >= torch.cuda.device_count():
        return {
            "status": "error",
            "error": (f"GPU {config['gpu']} requested but only "
                      f"{torch.cuda.device_count()} CUDA device(s) are visible"),
        }

    if config.get("verbose"):
        print(f"MXfold2 Model Comparison")
        print(f"Input: {input_file}")
        print(f"Models: {', '.join(models)}")
        print("=" * 60)

    # Load sequences once (an empty/header-less FASTA is an error, not a green
    # "Compared N/N models" with 0 sequences - BUG-AK).
    test_dataset = FastaDataset(str(input_file))
    if len(test_dataset) == 0:
        return {
            "status": "error",
            "error": f"No sequences found in input file: {input_file}",
        }
    test_loader = DataLoader(test_dataset, batch_size=1, shuffle=False)

    results = []
    comparison_data = []

    for model_name in models:
        if config.get("verbose"):
            print(f"\n🧬 Running model: {model_name}")

        with timing_context(f"model_{model_name}") as timer:
            try:
                # Create predictor args
                args = create_mxfold2_args(
                    model_type=model_name,
                    input_file=str(input_file),
                    gpu=config["gpu"],
                    seed=config["seed"]
                )

                # Initialize predictor
                predictor = Predict()
                predictor.test_loader = test_loader

                # Neural models: architecture + checkpoint come from the bundled
                # TrainSetAB.conf (BUG-D).
                pretrained = None
                if model_name != "Turner":
                    try:
                        from lib.utils import prepare_pretrained
                        pretrained = prepare_pretrained(model_name, args)
                        if config.get("verbose") and pretrained.get("applied"):
                            print(f"  ✓ {pretrained['message']}")
                    except Exception as e:
                        pretrained = {"applied": False, "message": f"could not read bundled config: {e}"}

                # Build model
                model, model_config = predictor.build_model(args)
                if config["gpu"] >= 0:
                    model = model.to(f"cuda:{config['gpu']}")
                predictor.model = model

                if model_name != "Turner":
                    try:
                        from lib.utils import load_pretrained_for
                        info = load_pretrained_for(model, args, pretrained, indent="  ")
                        if config.get("verbose"):
                            print(("  ✓ " if info["loaded"] else "  ⚠ ") + info["message"].strip())
                    except Exception as e:
                        if config.get("verbose"):
                            print(f"  ⚠ Could not load pre-trained parameters: {e}")

                # Run predictions
                predictions = []
                seq_count = 0

                model.eval()
                with torch.no_grad():
                    for headers, seqs, refs in test_loader:
                        seq_count += len(headers)
                        try:
                            scs, preds, bps = model(seqs)

                            for header, seq, sc, pred in zip(headers, seqs, scs, preds):
                                prediction = {
                                    "sequence_id": header,
                                    "sequence": seq,
                                    "structure": pred,
                                    "score": float(sc) if hasattr(sc, 'item') else float(sc),
                                    "length": len(seq)
                                }
                                predictions.append(prediction)

                                # Add to comparison data
                                comparison_data.append({
                                    "model": model_name,
                                    "sequence_id": header,
                                    "sequence_length": len(seq),
                                    "structure": pred,
                                    "score": float(sc) if hasattr(sc, 'item') else float(sc),
                                    "runtime_seconds": timer.elapsed if timer.elapsed else 0,
                                    "status": "success"
                                })

                                if config.get("verbose"):
                                    print(f"  {header}: {pred} ({sc:.2f})")

                        except Exception as e:
                            # Handle prediction errors gracefully
                            for header, seq in zip(headers, seqs):
                                prediction = {
                                    "sequence_id": header,
                                    "sequence": seq,
                                    "structure": "." * len(seq),
                                    "score": 0.0,
                                    "length": len(seq),
                                    "error": str(e)
                                }
                                predictions.append(prediction)

                                # Add error to comparison data
                                comparison_data.append({
                                    "model": model_name,
                                    "sequence_id": header,
                                    "sequence_length": len(seq),
                                    "structure": "." * len(seq),
                                    "score": 0.0,
                                    "runtime_seconds": timer.elapsed if timer.elapsed else 0,
                                    "status": "error",
                                    "error": str(e)
                                })

                                if config.get("verbose"):
                                    print(f"  ✗ {header}: Prediction failed - {e}")

                elapsed = time.time() - timer.start_time
                result = {
                    "model": model_name,
                    "sequences_processed": seq_count,
                    "runtime_seconds": elapsed,
                    "predictions": predictions,
                    "status": "success"
                }

                if config.get("verbose"):
                    print(f"  ✓ Completed in {elapsed:.3f}s ({seq_count} sequences)")

            except Exception as e:
                elapsed = timer.elapsed if timer.elapsed is not None else (time.time() - timer.start_time)
                result = {
                    "model": model_name,
                    "sequences_processed": 0,
                    "runtime_seconds": elapsed,
                    "predictions": [],
                    "status": "error",
                    "error": str(e)
                }
                if config.get("verbose"):
                    print(f"  ✗ Failed: {e}")

            results.append(result)

    # Save comparison results
    output_path = None
    if output_file:
        output_path = Path(output_file)
        raw_output = str(output_file)
        if raw_output.endswith(("/", "\\")) or output_path.is_dir():
            return {
                "status": "error",
                "error": (f"--output must be a file path, not a directory ({raw_output!r}); "
                          f"pass e.g. --output results/prediction.json"),
            }
        ensure_directory(output_path.parent)

        if str(output_path).endswith('.csv'):
            rows = save_csv(comparison_data, output_path)
            if rows == 0 and config.get("verbose"):
                print(f"\n⚠ {output_path} contains no comparison rows")
        else:
            # Default to JSON
            save_json({
                "results": results,
                "comparison": comparison_data,
                "metadata": config
            }, output_path)

        if config.get("verbose"):
            print(f"\n📊 Comparison results saved to: {output_path}")

    # Print summary
    if config.get("verbose"):
        print(f"\n📋 SUMMARY")
        print("-" * 40)
        total_time = 0
        for result in results:
            status = "✓" if result["status"] == "success" else "✗"
            runtime = result["runtime_seconds"]
            total_time += runtime
            print(f"{status} {result['model']:8s}: {runtime:6.3f}s ({result['sequences_processed']} seqs)")
        print(f"Total time: {total_time:.3f}s")

    succeeded = [r for r in results if r["status"] == "success"]
    failed = [r for r in results if r["status"] != "success"]
    outcome = {
        "results": results,
        "comparison": comparison_data,
        "output_file": str(output_path) if output_path else None,
        "metadata": {
            "input_file": str(input_file),
            "config": config,
            "total_sequences": len(comparison_data) // len(models) if comparison_data else 0,
            "total_runtime": sum(r["runtime_seconds"] for r in results),
            "models_succeeded": len(succeeded),
            "models_failed": len(failed)
        }
    }
    if not succeeded:
        # every model failed -> the run as a whole failed (R17)
        outcome["status"] = "error"
        outcome["error"] = "All {} model(s) failed: {}".format(
            len(models),
            "; ".join("{}: {}".format(r["model"], r.get("error", "unknown error")) for r in failed)
        )
    else:
        outcome["status"] = "success"
        if failed:
            outcome["partial"] = True
            outcome["warning"] = "; ".join(
                "{}: {}".format(r["model"], r.get("error", "unknown error")) for r in failed
            )
    return outcome

# ==============================================================================
# CLI Interface
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('--input', '-i', required=True, help='Input FASTA file')
    parser.add_argument('--output', '-o', help='Output file (.csv or .json)')
    parser.add_argument('--config', '-c', help='Config file (JSON)')
    # None (not 'Turner,Mix') so an omitted flag does not override --config.
    parser.add_argument('--models', '-m', default=None,
                       help='Comma-separated list of models to compare (default: Turner,Mix)')
    parser.add_argument('--gpu', type=int, default=-1, help='GPU device (-1 for CPU)')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')

    args = parser.parse_args()

    # Load config if provided
    config = None
    if args.config:
        try:
            config = load_config(args.config, VALID_MODELS)
        except ValueError as e:
            print(f"\u274c Invalid config: {e}")
            return 2

    # Override config with CLI args (only what the user actually passed)
    overrides = {}
    if args.models is not None:
        overrides["models"] = [m.strip() for m in args.models.split(',')]
    if args.gpu != -1:
        overrides["gpu"] = args.gpu
    if args.verbose:
        overrides["verbose"] = True

    # Run
    try:
        result = run_model_comparison(
            input_file=args.input,
            output_file=args.output,
            config=config,
            **overrides
        )

        if result["status"] == "success":
            successful_models = result['metadata']['models_succeeded']
            total_models = len(result['results'])
            total_seqs = result['metadata']['total_sequences']

            if result.get("partial"):
                print(f"\n⚠️  Partial: Compared {successful_models}/{total_models} models")
                print(f"   Failed: {result['warning']}")
            else:
                print(f"\n✅ Success: Compared {successful_models}/{total_models} models")
            print(f"   Processed {total_seqs} sequences")
            if args.output:
                print(f"   Results saved to: {result['output_file']}")
            print(f"   Total time: {result['metadata']['total_runtime']:.3f}s")
            return 0
        else:
            print(f"\n❌ Error: {result['error']}")
            if "suggestion" in result:
                print(f"   Suggestion: {result['suggestion']}")
            return 1

    except Exception as e:
        print(f"\n❌ Script error: {e}")
        return 1

if __name__ == '__main__':
    exit(main())