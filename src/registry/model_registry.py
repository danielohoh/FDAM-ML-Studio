"""Model Registry: persist and query trained-model metadata.

Every saved model is recorded here with its version, task, status, metrics,
and feature schema. The registry is backed by
``metadata/model_registry.json`` (a JSON array) with the same
read-modify-write pattern used by the Dataset Registry.

Model statuses follow the lifecycle::

    experiment → staging → production → archived

Only **one** version per ``model_name`` may be ``production`` at a time.
Promoting a new version automatically demotes the current production model
to ``staging``.

Verification:
    >>> from src.registry.model_registry import get_model
    >>> get_model("nonexistent", "v1") is None
    True
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from src.config.constants import (
    MODEL_REGISTRY_FILE,
    STATUS_ARCHIVED,
    STATUS_PRODUCTION,
    STATUS_STAGING,
)
from src.config.settings import get_settings


# ─── Record ──────────────────────────────────────────────────────────────
@dataclass
class ModelRecord:
    """Persistent metadata for a single trained model version.

    Attributes:
        model_name:     Human-readable model identifier.
        version:        Version string (``"v1"``, ``"v2"``, …).
        task:           Task type (``"classification"``, …).
        algorithm:      Model algorithm key (``"random_forest"``, …).
        status:         Lifecycle status (experiment → staging → production → archived).
        model_dir:      Absolute path to the directory holding model artifacts.
        primary_metric: Metric used for best-model comparison.
        primary_value:  Value of ``primary_metric`` on the test set.
        created_at:     ISO 8601 creation timestamp (KST).
        metrics:        Full evaluation metrics dict.
        feature_schema: Serialized :class:`~src.preprocessing.feature_schema.FeatureSchema`.
    """

    model_name: str
    version: str
    task: str
    algorithm: str
    status: str
    model_dir: str
    primary_metric: str
    primary_value: float
    created_at: str
    metrics: dict = field(default_factory=dict)
    feature_schema: dict = field(default_factory=dict)
    # Phase 6-G: optional workspace / company / brand context (all default None
    # for backward compat with existing JSON files that pre-date Phase 6-G).
    workspace_id: str | None = field(default=None)
    company_id: str | None = field(default=None)
    brand_id: str | None = field(default=None)
    model_type_code: str | None = field(default=None)
    template_id: str | None = field(default=None)
    dataset_id: str | None = field(default=None)


# ─── Storage helpers ─────────────────────────────────────────────────────
def _registry_path() -> Path:
    return get_settings().METADATA_DIR / MODEL_REGISTRY_FILE


def _load_raw() -> list[dict]:
    path = _registry_path()
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8").strip()
    return json.loads(text) if text else []


def _save_raw(records: list[dict]) -> None:
    path = _registry_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


# ─── Internal append ─────────────────────────────────────────────────────
def _append_record(record: ModelRecord) -> None:
    """Append a new :class:`ModelRecord` to the registry JSON file."""
    records = _load_raw()
    records.append(asdict(record))
    _save_raw(records)


# ─── Public API ──────────────────────────────────────────────────────────
def get_model(model_name: str, version: str) -> ModelRecord | None:
    """Return the :class:`ModelRecord` for the given name and version, or ``None``."""
    for raw in _load_raw():
        if raw.get("model_name") == model_name and raw.get("version") == version:
            return ModelRecord(**raw)
    return None


def list_models() -> list[ModelRecord]:
    """Return all registered model records, oldest first."""
    return [ModelRecord(**raw) for raw in _load_raw()]


def list_model_versions(model_name: str) -> list[ModelRecord]:
    """Return all versions of ``model_name``, oldest first."""
    return [
        ModelRecord(**raw)
        for raw in _load_raw()
        if raw.get("model_name") == model_name
    ]


def promote_to_production(model_name: str, version: str) -> ModelRecord:
    """Promote ``version`` to ``production`` and demote the current production.

    If another version of ``model_name`` is currently ``production``, its
    status is changed to ``staging`` before the target version is promoted.

    Args:
        model_name: Model name to operate on.
        version:    Version to promote (e.g. ``"v2"``).

    Returns:
        The updated :class:`ModelRecord` for ``version``.

    Raises:
        ValueError: No record found for ``model_name`` / ``version``.
    """
    records = _load_raw()
    target_found = False

    for raw in records:
        if raw.get("model_name") != model_name:
            continue
        if raw.get("version") == version:
            raw["status"] = STATUS_PRODUCTION
            target_found = True
        elif raw.get("status") == STATUS_PRODUCTION:
            raw["status"] = STATUS_STAGING

    if not target_found:
        raise ValueError(
            f"Model '{model_name}' version '{version}' not found in the registry."
        )

    _save_raw(records)
    return get_model(model_name, version)  # type: ignore[return-value]


def archive_model(model_name: str, version: str) -> ModelRecord:
    """Set the status of ``version`` to ``archived``.

    Args:
        model_name: Model name.
        version:    Version to archive.

    Returns:
        The updated :class:`ModelRecord`.

    Raises:
        ValueError: No record found.
    """
    records = _load_raw()
    target_found = False

    for raw in records:
        if raw.get("model_name") == model_name and raw.get("version") == version:
            raw["status"] = STATUS_ARCHIVED
            target_found = True
            break

    if not target_found:
        raise ValueError(
            f"Model '{model_name}' version '{version}' not found in the registry."
        )

    _save_raw(records)
    return get_model(model_name, version)  # type: ignore[return-value]


__all__ = [
    "ModelRecord",
    "_append_record",
    "archive_model",
    "get_model",
    "list_model_versions",
    "list_models",
    "promote_to_production",
]
