"""DatasetRepository Protocol — the single contract for dataset persistence.

Both the JSON-file backend and the PostgreSQL backend implement this Protocol.
Callers import from here; they never depend on a concrete implementation
directly.

Usage::

    from src.repositories import get_dataset_repository
    repo = get_dataset_repository()        # honours STORAGE_BACKEND env var
    record = repo.register(path, name, profile)
    record = repo.get_by_id("ds_20260604_0001")
    records = repo.list_all()

Verification::

    >>> from src.repositories.dataset_repo import DatasetRepository
    >>> DatasetRepository.__name__
    'DatasetRepository'
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from src.datasets.profiler import DatasetProfile
from src.datasets.registry import DatasetRecord


@runtime_checkable
class DatasetRepository(Protocol):
    """Structural interface for Dataset persistence backends.

    All methods are **synchronous** to match the existing Phase 1-3 call chain.
    The PostgreSQL implementation wraps async DB calls using a sync SQLAlchemy
    engine so callers do not need to ``await``.

    Implementors:
        - :class:`~src.repositories.json.dataset_json_repo.DatasetJsonRepository`
        - :class:`~src.repositories.postgres.dataset_pg_repo.DatasetPgRepository`
    """

    def register(
        self,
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
        """Register a CSV file and return its :class:`~src.datasets.registry.DatasetRecord`.

        Implementations MUST deduplicate by SHA-256 file hash:
        if a record with the same hash already exists, return that record
        without creating a duplicate.

        Args:
            file_path:    Path to the uploaded CSV file (used to compute the
                          SHA-256 hash and stored as ``source_path``).
            dataset_name: Human-readable name for the dataset.
            profile:      Pre-computed :class:`~src.datasets.profiler.DatasetProfile`.
            workspace_id: Optional workspace context (Phase 6-G).
            company_id:   Optional company context (Phase 6-G).
            brand_id:     Optional brand context (Phase 6-G).
            dataset_type: Optional semantic category (Phase 6-G).
            model_type_code: Optional model type reference (Phase 6-G).
            template_id:  Optional feature template reference (Phase 6-G).

        Returns:
            The newly created or the existing (deduped) :class:`DatasetRecord`.
        """
        ...

    def get_by_id(self, dataset_id: str) -> DatasetRecord | None:
        """Return the :class:`DatasetRecord` for ``dataset_id``, or ``None``."""
        ...

    def list_all(self) -> list[DatasetRecord]:
        """Return all registered datasets, oldest first."""
        ...


__all__ = ["DatasetRepository"]
