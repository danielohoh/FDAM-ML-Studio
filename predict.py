"""FDAM ML Studio - CLI prediction entrypoint.

This file is a Phase 1-A placeholder. The full prediction CLI lands in MVP-1.

Planned usage (not yet functional):
    python predict.py \\
        --model-name sample_predictor \\
        --version v1 \\
        --input data/samples/predict_sample.csv \\
        --output outputs/predictions/result.csv
"""
from __future__ import annotations

# TODO(MVP-1): wire up Typer app, model loader, predictor, output writer.

if __name__ == "__main__":
    raise SystemExit(
        "predict.py is a placeholder for MVP-1. "
        "See docs/spec.md section 22 for the planned implementation."
    )
