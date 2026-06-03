"""Prediction logger: append prediction entries to a JSONL log file.

Every inference (single or batch) is recorded in
``metadata/prediction_logs.jsonl``. Each line is a self-contained JSON
object.  The original input is never stored — only its SHA-256 hash is
kept for traceability without storing potentially sensitive data.

Log entry format (from docs/spec.md §23)::

    {
        "request_id":   "req_20260603_160500_000001",
        "model_name":   "sales_drop_predictor",
        "version":      "v1",
        "input_hash":   "a1b2c3d4...",
        "prediction":   1,
        "probability":  0.82,
        "score":        null,
        "predicted_at": "2026-06-03T16:05:00+09:00",
        "caller":       "local",
        "latency_ms":   23.0
    }

Verification:
    >>> from src.serving.prediction_logger import log_prediction
    >>> rid = log_prediction("my_model", "v1", {"f1": 1.0}, prediction=0)
    >>> rid.startswith("req_")
    True
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from src.config.constants import PREDICTION_LOGS_FILE
from src.config.settings import get_settings

# KST offset (+09:00)
_KST = timezone(timedelta(hours=9))
_REQ_COUNTER: list[int] = [0]  # simple in-process counter for uniqueness


# ─── Log entry ───────────────────────────────────────────────────────────
@dataclass
class PredictionLogEntry:
    """Single prediction log record written as one JSONL line."""

    request_id: str
    model_name: str
    version: str
    input_hash: str
    prediction: Any
    probability: float | None
    score: float | None
    predicted_at: str
    caller: str
    latency_ms: float


# ─── Helpers ─────────────────────────────────────────────────────────────
def _log_path() -> Path:
    return get_settings().METADATA_DIR / PREDICTION_LOGS_FILE


def _generate_request_id() -> str:
    _REQ_COUNTER[0] += 1
    ts = datetime.now(_KST).strftime("%Y%m%d_%H%M%S")
    return f"req_{ts}_{_REQ_COUNTER[0]:06d}"


def _input_hash(input_data: dict | Any) -> str:
    """SHA-256 of the JSON-serialised input, truncated to 16 hex chars."""
    try:
        serialised = json.dumps(input_data, sort_keys=True, default=str)
    except Exception:
        serialised = str(input_data)
    return hashlib.sha256(serialised.encode()).hexdigest()[:16]


# ─── Public API ──────────────────────────────────────────────────────────
def log_prediction(
    model_name: str,
    version: str,
    input_data: dict | Any,
    prediction: Any,
    *,
    probability: float | None = None,
    score: float | None = None,
    latency_ms: float = 0.0,
    caller: str = "local",
) -> str:
    """Append one prediction record to the JSONL log file.

    Args:
        model_name:  Model identifier.
        version:     Model version string.
        input_data:  Original input (dict or DataFrame row).  Only its
                     hash is stored.
        prediction:  Raw prediction value (int or float).
        probability: Class probability for classification models.
        score:       Anomaly score for anomaly models.
        latency_ms:  End-to-end inference latency.
        caller:      Identifier of the caller (default ``"local"``).

    Returns:
        The ``request_id`` of the created log entry.
    """
    request_id = _generate_request_id()
    now_kst = datetime.now(_KST).isoformat(timespec="seconds")

    entry = PredictionLogEntry(
        request_id=request_id,
        model_name=model_name,
        version=version,
        input_hash=_input_hash(input_data),
        prediction=prediction,
        probability=probability,
        score=score,
        predicted_at=now_kst,
        caller=caller,
        latency_ms=latency_ms,
    )

    log_file = _log_path()
    log_file.parent.mkdir(parents=True, exist_ok=True)

    with log_file.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")

    return request_id


__all__ = [
    "PredictionLogEntry",
    "log_prediction",
]
