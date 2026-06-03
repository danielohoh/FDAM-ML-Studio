"""FDAM ML Studio - CLI training entrypoint.

This file is a Phase 1-A placeholder. The full CLI training pipeline lands in MVP-1.

Planned usage (not yet functional):
    python train.py \\
        --dataset data/samples/sample_classification.csv \\
        --target target \\
        --task classification \\
        --models lightgbm,xgboost,random_forest \\
        --model-name sample_predictor
"""
from __future__ import annotations

# TODO(MVP-1): wire up Typer app, dataset loader, trainer, evaluator, registry writer.

if __name__ == "__main__":
    raise SystemExit(
        "train.py is a placeholder for MVP-1. "
        "See docs/spec.md sections 16-21 for the planned implementation."
    )
