"""Model saver: write trained-model artifacts to disk and register them.

:func:`save_model` is the single entry point for persisting a trained
model. It creates the versioned artifact directory, serialises all
required files, and registers the model via the Repository layer.

Directory layout::

    models/{model_name}/{version}/
    ├── model.joblib              # fitted estimator (joblib)
    ├── metrics.json              # evaluation metrics from ModelMetrics
    ├── features.json             # feature schema from FeatureSchema
    ├── config.json               # training configuration
    ├── label_info.json           # target label info (classification only)
    └── feature_importance.csv    # top features by importance (if supported)

Backend selection:
    When ``STORAGE_BACKEND=json`` (default), the repository delegates to the
    existing JSON file (``metadata/model_registry.json``).  When
    ``STORAGE_BACKEND=postgres``, the repository inserts into the
    ``model_versions`` DB table.  No other code changes are required.

Verification:
    >>> # (see Phase 1-E smoke test in docs/usage.md)
"""
from __future__ import annotations

import csv
import json
import sys
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import pandas as pd

from src.config.constants import (
    DEFAULT_RANDOM_STATE,
    DEFAULT_THRESHOLD,
    STATUS_EXPERIMENT,
    TASK_CLASSIFICATION,
)
from src.config.settings import get_settings
from src.evaluation.evaluator import ModelMetrics
from src.evaluation.feature_importance import get_feature_importance
from src.preprocessing.feature_schema import FeatureSchema
from src.registry.model_registry import ModelRecord
from src.registry.versioning import get_next_version

# KST offset
_KST = timezone(timedelta(hours=9))


# ─── Helpers ─────────────────────────────────────────────────────────────
def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def _write_feature_importance_csv(path: Path, rows) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["feature", "importance", "rank"])
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {"feature": row.feature, "importance": row.importance, "rank": row.rank}
            )


def _python_version() -> str:
    vi = sys.version_info
    return f"{vi.major}.{vi.minor}.{vi.micro}"


# ─── Saver ───────────────────────────────────────────────────────────────
def save_model(
    model,
    model_name: str,
    task: str,
    algorithm: str,
    metrics: ModelMetrics,
    feature_schema: FeatureSchema,
    primary_metric: str,
    *,
    threshold: float = DEFAULT_THRESHOLD,
    random_state: int = DEFAULT_RANDOM_STATE,
    feature_names: list[str] | None = None,
    target_series: pd.Series | None = None,
    workspace_id: str | None = None,
    company_id: str | None = None,
    brand_id: str | None = None,
    model_type_code: str | None = None,
    template_id: str | None = None,
    dataset_id: str | None = None,
) -> ModelRecord:
    """Serialise a trained model and register it in the Model Registry.

    Uses the Repository layer (honouring ``STORAGE_BACKEND``) to persist the
    :class:`~src.registry.model_registry.ModelRecord`.  When
    ``STORAGE_BACKEND=json`` (default), the JSON file is updated exactly as
    before (backward-compatible).  When ``STORAGE_BACKEND=postgres``, the
    record is inserted into the ``model_versions`` DB table.

    Args:
        model:          Fitted sklearn-compatible estimator.
        model_name:     Human-readable model identifier (used as directory name).
        task:           Task type string.
        algorithm:      Algorithm key (e.g. ``"random_forest"``).
        metrics:        Evaluation metrics from :func:`~src.evaluation.evaluator.evaluate_model`.
        feature_schema: Feature schema from :class:`~src.preprocessing.feature_schema.FeatureSchema`.
        primary_metric: Primary comparison metric name.
        threshold:      Prediction threshold stored in ``config.json``.
        random_state:   Random seed stored in ``config.json``.
        feature_names:  Column names for feature importance extraction.
        target_series:  Target column (used to write ``label_info.json`` for
                        classification tasks).

    Returns:
        The newly created :class:`~src.registry.model_registry.ModelRecord`.
    """
    from src.repositories import get_model_version_repository

    settings = get_settings()
    now_kst = datetime.now(_KST).isoformat(timespec="seconds")

    # ── Determine version via repository ────────────────────────────────
    repo = get_model_version_repository()
    existing_versions = [asdict(r) for r in repo.list_by_name(model_name)]
    version = get_next_version(model_name, existing_versions)

    # ── Create artifact directory ────────────────────────────────────────
    model_dir: Path = settings.MODEL_DIR / model_name / version
    model_dir.mkdir(parents=True, exist_ok=True)

    # ── model.joblib ─────────────────────────────────────────────────────
    joblib.dump(model, model_dir / "model.joblib")

    # ── metrics.json ─────────────────────────────────────────────────────
    _write_json(model_dir / "metrics.json", metrics.metrics)

    # ── features.json ────────────────────────────────────────────────────
    features_dict = feature_schema.to_dict()
    if feature_names:
        # Persist ordered feature list for predictor column alignment
        features_dict["feature_names"] = list(feature_names)
    _write_json(model_dir / "features.json", features_dict)

    # ── config.json ──────────────────────────────────────────────────────
    config: dict = {
        "model_name": model_name,
        "version": version,
        "task": task,
        "algorithm": algorithm,
        "primary_metric": primary_metric,
        "threshold": threshold,
        "random_state": random_state,
        "python_version": _python_version(),
        "created_at": now_kst,
        "created_by": "local_user",
    }
    _write_json(model_dir / "config.json", config)

    # ── label_info.json (classification only) ────────────────────────────
    if task == TASK_CLASSIFICATION and target_series is not None:
        clean_y = target_series.dropna()
        classes = sorted(clean_y.unique().tolist())
        label_info: dict = {
            "target": target_series.name or "target",
            "classes": classes,
            "class_distribution": {
                str(cls): int((clean_y == cls).sum()) for cls in classes
            },
        }
        _write_json(model_dir / "label_info.json", label_info)

    # ── feature_importance.csv ───────────────────────────────────────────
    if feature_names:
        importance_rows = get_feature_importance(model, feature_names)
        if importance_rows:
            _write_feature_importance_csv(
                model_dir / "feature_importance.csv", importance_rows
            )

    # ── Register via Repository (json or postgres) ───────────────────────
    record = ModelRecord(
        model_name=model_name,
        version=version,
        task=task,
        algorithm=algorithm,
        status=STATUS_EXPERIMENT,
        model_dir=str(model_dir),
        primary_metric=primary_metric,
        primary_value=metrics.primary_value,
        created_at=now_kst,
        metrics=metrics.metrics,
        feature_schema=feature_schema.to_dict(),
        workspace_id=workspace_id,
        company_id=company_id,
        brand_id=brand_id,
        model_type_code=model_type_code,
        template_id=template_id,
        dataset_id=dataset_id,
    )
    repo.save(record)
    return record


__all__ = ["save_model"]
