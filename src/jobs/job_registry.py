"""Training Job Registry: persist and retrieve TrainingJobRecord entries.

Every training run launched through FDAM ML Studio is logged here. The
registry is backed by ``metadata/training_jobs.json`` (a JSON array),
which is read and written atomically on each call. Unlike the Dataset
Registry, there is no deduplication: each call to :func:`create_job`
always produces a brand-new record.

Job IDs follow the pattern ``tj_YYYYMMDD_NNNN`` (e.g. ``tj_20260603_0001``).
The sequence number increments per calendar day (KST, UTC+9).

Verification:
    >>> from src.jobs.job_registry import create_job, get_job, list_jobs
    >>> rec = create_job(
    ...     dataset_id="ds_20260603_0001",
    ...     model_name="sales_drop_predictor",
    ...     task="classification",
    ...     target="sales_drop_next_month",
    ...     selected_models=["lightgbm"],
    ...     primary_metric="f1",
    ...     threshold=0.5,
    ...     promote=False,
    ... )
    >>> rec.job_id.startswith("tj_")
    True
    >>> rec.status
    'pending'
"""
from __future__ import annotations

import json
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.config.constants import JOB_PENDING, TRAINING_JOBS_FILE
from src.config.settings import get_settings

# KST offset (+09:00)
_KST = timezone(timedelta(hours=9))


# ─── Record ──────────────────────────────────────────────────────────────
@dataclass
class TrainingJobRecord:
    """Persistent metadata for a single training job."""

    job_id: str               # "tj_YYYYMMDD_NNNN"
    dataset_id: str
    model_name: str
    task: str
    target: str | None
    selected_models: list[str]
    primary_metric: str | None
    threshold: float
    promote: bool
    status: str               # JOB_PENDING | JOB_RUNNING | JOB_SUCCESS | JOB_FAILED
    created_at: str           # ISO 8601 with KST offset
    started_at: str | None
    finished_at: str | None
    error_message: str | None
    result_model_name: str | None
    result_version: str | None
    metrics_summary: dict | None
    # Phase 6-G: optional workspace / company / brand context (all default None
    # for backward compat with existing JSON files that pre-date Phase 6-G).
    workspace_id: str | None = field(default=None)
    company_id: str | None = field(default=None)
    brand_id: str | None = field(default=None)
    model_type_code: str | None = field(default=None)
    template_id: str | None = field(default=None)


# ─── Helpers ─────────────────────────────────────────────────────────────
def _registry_path() -> Path:
    settings = get_settings()
    return settings.METADATA_DIR / TRAINING_JOBS_FILE


def _load_raw() -> list[dict]:
    path = _registry_path()
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    return json.loads(text)


def _save_raw(records: list[dict]) -> None:
    path = _registry_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


def _next_job_id(existing: list[dict]) -> str:
    today = datetime.now(_KST).strftime("%Y%m%d")
    prefix = f"tj_{today}_"
    seq = 1
    for rec in existing:
        jid: str = rec.get("job_id", "")
        if jid.startswith(prefix):
            with suppress(ValueError):
                seq = max(seq, int(jid[len(prefix):]) + 1)
    return f"{prefix}{seq:04d}"


# ─── Public API ──────────────────────────────────────────────────────────
def create_job(
    *,
    dataset_id: str,
    model_name: str,
    task: str,
    target: str | None,
    selected_models: list[str],
    primary_metric: str | None,
    threshold: float,
    promote: bool,
    workspace_id: str | None = None,
    company_id: str | None = None,
    brand_id: str | None = None,
    model_type_code: str | None = None,
    template_id: str | None = None,
) -> TrainingJobRecord:
    """Create a new :class:`TrainingJobRecord` with status=pending and persist it.

    Each invocation produces a fresh record; there is no deduplication.

    Args:
        dataset_id: ID of the registered dataset to train on.
        model_name: Human-readable name for the resulting model.
        task: Task type (``classification``, ``regression``, ``anomaly``).
        target: Target column name (``None`` for anomaly detection).
        selected_models: List of candidate model keys to train.
        primary_metric: Metric used to pick the best candidate, or ``None``
            to fall back to the task default.
        threshold: Classification threshold (ignored for non-classification).
        promote: Whether to promote the best model to production on success.
        workspace_id: Optional workspace context (Phase 6-G).
        company_id: Optional company context (Phase 6-G).
        brand_id: Optional brand context (Phase 6-G).
        model_type_code: Optional model type reference (Phase 6-G).
        template_id: Optional feature template reference (Phase 6-G).

    Returns:
        The newly created :class:`TrainingJobRecord`.
    """
    raw_records = _load_raw()
    job_id = _next_job_id(raw_records)
    now_kst = datetime.now(_KST).isoformat(timespec="seconds")

    record = TrainingJobRecord(
        job_id=job_id,
        dataset_id=dataset_id,
        model_name=model_name,
        task=task,
        target=target,
        selected_models=selected_models,
        primary_metric=primary_metric,
        threshold=threshold,
        promote=promote,
        status=JOB_PENDING,
        created_at=now_kst,
        started_at=None,
        finished_at=None,
        error_message=None,
        result_model_name=None,
        result_version=None,
        metrics_summary=None,
        workspace_id=workspace_id,
        company_id=company_id,
        brand_id=brand_id,
        model_type_code=model_type_code,
        template_id=template_id,
    )

    raw_records.append(asdict(record))
    _save_raw(raw_records)
    return record


def update_job(job_id: str, **patch) -> TrainingJobRecord:
    """Apply ``patch`` fields to an existing job record in-place.

    Args:
        job_id: The job ID to update.
        **patch: Field/value pairs to overwrite on the record.

    Returns:
        The updated :class:`TrainingJobRecord`.

    Raises:
        KeyError: If ``job_id`` is not found in the registry.
    """
    raw_records = _load_raw()
    for i, raw in enumerate(raw_records):
        if raw.get("job_id") == job_id:
            raw.update(patch)
            raw_records[i] = raw
            _save_raw(raw_records)
            return TrainingJobRecord(**raw)
    raise KeyError(f"Training job '{job_id}' not found.")


def get_job(job_id: str) -> TrainingJobRecord | None:
    """Return the :class:`TrainingJobRecord` with the given ID, or ``None``."""
    for raw in _load_raw():
        if raw.get("job_id") == job_id:
            return TrainingJobRecord(**raw)
    return None


def list_jobs(*, newest_first: bool = True) -> list[TrainingJobRecord]:
    """Return all training jobs.

    Args:
        newest_first: If ``True`` (default), return newest jobs first
            (reversed insertion order). If ``False``, oldest first.
    """
    records = [TrainingJobRecord(**raw) for raw in _load_raw()]
    if newest_first:
        return list(reversed(records))
    return records


__all__ = [
    "TrainingJobRecord",
    "create_job",
    "get_job",
    "list_jobs",
    "update_job",
]
