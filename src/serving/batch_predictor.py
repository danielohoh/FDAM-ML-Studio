"""Batch predictor: run inference over many rows from a DataFrame or CSV.

Reads a feature DataFrame (or CSV path), runs :func:`predict_single`-level
logic in batch, appends result columns, and optionally saves the output CSV
to ``outputs/predictions/``.

Output columns added to the result DataFrame:

- ``prediction``              — predicted class (int) or value (float)
- ``prediction_label``        — human-readable label (classification only)
- ``prediction_probability``  — positive-class probability (binary classif.)
- ``prediction_score``        — anomaly score (anomaly models)
- ``model_name``              — model identifier
- ``model_version``           — version string
- ``predicted_at``            — ISO 8601 timestamp (KST)

Verification:
    >>> from src.serving.batch_predictor import predict_batch
    >>> # (requires a saved + promoted model — see Phase 1-F smoke test)
"""
from __future__ import annotations

import contextlib
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config.settings import get_settings
from src.serving.predictor import FDAMPredictionError, _prepare_input, load_model_artifacts

# KST offset
_KST = timezone(timedelta(hours=9))


# ─── Result ──────────────────────────────────────────────────────────────
@dataclass
class BatchPredictResult:
    """Output of :func:`predict_batch`.

    Attributes:
        model_name:  Model identifier used.
        version:     Model version used.
        n_rows:      Number of rows predicted.
        result_df:   Original DataFrame plus prediction columns.
        output_path: Absolute path of the saved CSV, or ``None``.
    """

    model_name: str
    version: str
    n_rows: int
    result_df: pd.DataFrame
    output_path: str | None


# ─── Batch predictor ─────────────────────────────────────────────────────
def predict_batch(
    model_name: str,
    input_df: pd.DataFrame | str | Path,
    *,
    version: str | None = None,
    threshold: float | None = None,
    save_output: bool = False,
    output_dir: str | Path | None = None,
    log: bool = True,
    caller: str = "local",
) -> BatchPredictResult:
    """Run batch inference over a DataFrame or CSV file.

    Args:
        model_name:  Model to use.
        input_df:    Feature DataFrame, or a path to a CSV file.
        version:     Specific model version; ``None`` uses production.
        threshold:   Override the saved classification threshold.
        save_output: When ``True``, writes the result CSV to disk.
        output_dir:  Directory for the output CSV.  Defaults to
                     ``{OUTPUT_DIR}/predictions/``.
        log:         When ``True``, logs the batch to the prediction log.
        caller:      Identifier stored in the prediction log.

    Returns:
        A :class:`BatchPredictResult` with the enriched DataFrame.
    """
    # ── Load input ───────────────────────────────────────────────────────
    if isinstance(input_df, (str, Path)):
        from src.datasets.loader import load_csv

        input_df = load_csv(input_df)

    if not isinstance(input_df, pd.DataFrame):
        raise FDAMPredictionError("input_df must be a DataFrame or a path to a CSV file.")

    start = time.perf_counter()
    artifacts = load_model_artifacts(model_name, version)
    t = threshold if threshold is not None else artifacts.threshold

    predictions: list[Any] = []
    labels: list[str | None] = []
    probabilities: list[float | None] = []
    scores: list[float | None] = []

    # ── Batch inference ──────────────────────────────────────────────────
    for _, row in input_df.iterrows():
        row_dict = row.to_dict()
        X, _ = _prepare_input(row_dict, artifacts)

        raw_pred = artifacts.model.predict(X)[0]
        probability: float | None = None
        score: float | None = None
        label: str | None = None

        if artifacts.task == "classification":
            if hasattr(artifacts.model, "predict_proba"):
                proba = artifacts.model.predict_proba(X)[0]
                if len(proba) == 2:
                    probability = float(proba[1])
                    raw_pred = int(probability >= t)
            prediction = int(raw_pred)
            if artifacts.label_info:
                classes = artifacts.label_info.get("classes", [])
                if prediction < len(classes):
                    label = str(classes[prediction])

        elif artifacts.task == "anomaly":
            prediction = int(raw_pred)
            label = "anomaly" if prediction == -1 else "normal"
            if hasattr(artifacts.model, "score_samples"):
                with contextlib.suppress(Exception):
                    score = float(artifacts.model.score_samples(X)[0])
        else:
            prediction = float(raw_pred)

        predictions.append(prediction)
        labels.append(label)
        probabilities.append(probability)
        scores.append(score)

    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    now_kst = datetime.now(_KST).isoformat(timespec="seconds")

    # ── Build result DataFrame ───────────────────────────────────────────
    result = input_df.copy()
    result["prediction"] = predictions
    result["prediction_label"] = labels
    result["prediction_probability"] = probabilities
    result["prediction_score"] = scores
    result["model_name"] = artifacts.model_name
    result["model_version"] = artifacts.version
    result["predicted_at"] = now_kst

    # ── Log (single batch entry) ─────────────────────────────────────────
    output_path: str | None = None
    if log:
        from src.serving.prediction_logger import log_prediction as _log

        _log(
            model_name=artifacts.model_name,
            version=artifacts.version,
            input_data={"n_rows": len(input_df), "columns": list(input_df.columns)},
            prediction=len([p for p in predictions if p not in (0, 1.0) or p == 1]),
            latency_ms=elapsed_ms,
            caller=caller,
        )

    # ── Save output CSV ──────────────────────────────────────────────────
    if save_output:
        settings = get_settings()
        out_dir = Path(output_dir) if output_dir else settings.OUTPUT_DIR / "predictions"
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(_KST).strftime("%Y%m%d_%H%M%S")
        filename = f"{artifacts.model_name}_{artifacts.version}_{ts}.csv"
        out_path = out_dir / filename
        result.to_csv(out_path, index=False, encoding="utf-8")
        output_path = str(out_path)

    return BatchPredictResult(
        model_name=artifacts.model_name,
        version=artifacts.version,
        n_rows=len(input_df),
        result_df=result,
        output_path=output_path,
    )


__all__ = [
    "BatchPredictResult",
    "predict_batch",
]
