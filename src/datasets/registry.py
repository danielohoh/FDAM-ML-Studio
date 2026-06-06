"""Dataset Registry: persist and retrieve DatasetRecord entries.

Every CSV that enters FDAM ML Studio is registered here. The registry
is backed by ``metadata/datasets.json`` (a JSON array), which is read
and written atomically on each call. Deduplication is by SHA-256 hash:
registering the same file twice returns the original record.

Dataset IDs follow the pattern ``ds_YYYYMMDD_NNNN`` (e.g. ``ds_20260603_0001``).
The sequence number increments per calendar day (KST, UTC+9).

Verification:
    >>> from src.datasets.loader import load_csv
    >>> from src.datasets.profiler import profile_dataset
    >>> from src.datasets.registry import register_dataset
    >>> df = load_csv("data/samples/sample_classification.csv")
    >>> p = profile_dataset(df)
    >>> rec = register_dataset("data/samples/sample_classification.csv", "test_ds", p)
    >>> rec.dataset_id.startswith("ds_")
    True
"""
from __future__ import annotations

import hashlib
import json
from contextlib import suppress
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.config.constants import DATASETS_REGISTRY_FILE
from src.config.settings import get_settings
from src.datasets.profiler import DatasetProfile

# KST offset (+09:00)
_KST = timezone(timedelta(hours=9))
_HASH_CHUNK = 8192


# ─── Record ──────────────────────────────────────────────────────────────
@dataclass
class DatasetRecord:
    """Persistent metadata for a single registered dataset."""

    dataset_id: str           # "ds_YYYYMMDD_NNNN"
    dataset_name: str
    source_type: str          # "csv"
    source_path: str          # path string as provided by caller
    original_filename: str    # file stem + suffix
    file_hash: str            # SHA-256 hex digest (64 chars)
    row_count: int
    column_count: int
    schema_json: dict[str, str]
    missing_summary: dict[str, float]
    created_at: str           # ISO 8601 with KST offset
    created_by: str           # "local_user"
    # Phase 6-G: optional workspace / company / brand context (all default None
    # for backward compat with existing JSON files that pre-date Phase 6-G).
    workspace_id: str | None = field(default=None)
    company_id: str | None = field(default=None)
    brand_id: str | None = field(default=None)
    dataset_type: str | None = field(default=None)
    model_type_code: str | None = field(default=None)
    template_id: str | None = field(default=None)


# ─── Helpers ─────────────────────────────────────────────────────────────
def _registry_path() -> Path:
    settings = get_settings()
    return settings.METADATA_DIR / DATASETS_REGISTRY_FILE


def _sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(_HASH_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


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


def _next_dataset_id(existing: list[dict]) -> str:
    today = datetime.now(_KST).strftime("%Y%m%d")
    prefix = f"ds_{today}_"
    seq = 1
    for rec in existing:
        did: str = rec.get("dataset_id", "")
        if did.startswith(prefix):
            with suppress(ValueError):
                seq = max(seq, int(did[len(prefix):]) + 1)
    return f"{prefix}{seq:04d}"


# ─── Public API ──────────────────────────────────────────────────────────
def register_dataset(
    file_path: str | Path,
    dataset_name: str,
    profile: DatasetProfile,
    *,
    workspace_id: str | None = None,
    company_id: str | None = None,
    brand_id: str | None = None,
    dataset_type: str | None = None,
    model_type_code: str | None = None,
    template_id: str | None = None,
) -> DatasetRecord:
    """Register a CSV file in the Dataset Registry.

    If a record with the same SHA-256 hash already exists, the original
    record is returned without modification (deduplication by content).

    Args:
        file_path: Path to the CSV file (used to compute the hash and
            stored as ``source_path``).
        dataset_name: Human-readable name for the dataset.
        profile: Pre-computed :class:`~src.datasets.profiler.DatasetProfile`.
        workspace_id: Optional workspace context (Phase 6-G).
        company_id: Optional company context (Phase 6-G).
        brand_id: Optional brand context (Phase 6-G).
        dataset_type: Optional semantic category (Phase 6-G).
        model_type_code: Optional model type reference (Phase 6-G).
        template_id: Optional feature template reference (Phase 6-G).

    Returns:
        The newly created or existing :class:`DatasetRecord`.
    """
    path = Path(file_path)
    file_hash = _sha256(path)

    raw_records = _load_raw()

    # ── Deduplication by hash ────────────────────────────────────────────
    for raw in raw_records:
        if raw.get("file_hash") == file_hash:
            return DatasetRecord(**raw)

    # ── Create new record ────────────────────────────────────────────────
    dataset_id = _next_dataset_id(raw_records)
    now_kst = datetime.now(_KST).isoformat(timespec="seconds")

    record = DatasetRecord(
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        source_type="csv",
        source_path=str(file_path),
        original_filename=path.name,
        file_hash=file_hash,
        row_count=profile.row_count,
        column_count=profile.column_count,
        schema_json=profile.schema_json,
        missing_summary=profile.missing_summary,
        created_at=now_kst,
        created_by="local_user",
        workspace_id=workspace_id,
        company_id=company_id,
        brand_id=brand_id,
        dataset_type=dataset_type,
        model_type_code=model_type_code,
        template_id=template_id,
    )

    raw_records.append(asdict(record))
    _save_raw(raw_records)
    return record


def get_dataset_by_id(dataset_id: str) -> DatasetRecord | None:
    """Return the :class:`DatasetRecord` with the given ID, or ``None``."""
    for raw in _load_raw():
        if raw.get("dataset_id") == dataset_id:
            return DatasetRecord(**raw)
    return None


def list_datasets() -> list[DatasetRecord]:
    """Return all registered datasets, oldest first."""
    return [DatasetRecord(**raw) for raw in _load_raw()]


__all__ = [
    "DatasetRecord",
    "get_dataset_by_id",
    "list_datasets",
    "register_dataset",
]
