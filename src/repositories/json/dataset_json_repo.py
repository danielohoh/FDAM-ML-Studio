"""JSON-file backed DatasetRepository implementation.

Delegates every call directly to the existing Phase 1-B module
(:mod:`src.datasets.registry`).  No logic is duplicated here — this class
is purely a structural adapter that makes the JSON backend satisfy the
:class:`~src.repositories.dataset_repo.DatasetRepository` Protocol.

Because the underlying module is not modified, all existing tests (Phase 1-B,
Phase 2-B-1) continue to pass unchanged.

Verification::

    >>> from src.repositories.json.dataset_json_repo import DatasetJsonRepository
    >>> from src.repositories.dataset_repo import DatasetRepository
    >>> isinstance(DatasetJsonRepository(), DatasetRepository)
    True
"""
from __future__ import annotations

from pathlib import Path

from src.datasets.profiler import DatasetProfile
from src.datasets.registry import (
    DatasetRecord,
    get_dataset_by_id,
    list_datasets,
    register_dataset,
)


class DatasetJsonRepository:
    """Thin wrapper around the JSON-file Dataset Registry.

    All storage is backed by ``metadata/datasets.json``.
    Satisfies the :class:`~src.repositories.dataset_repo.DatasetRepository`
    Protocol without inheriting from it.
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
        """Delegate to :func:`~src.datasets.registry.register_dataset`."""
        return register_dataset(
            file_path,
            dataset_name,
            profile,
            workspace_id=workspace_id,
            company_id=company_id,
            brand_id=brand_id,
            dataset_type=dataset_type,
            model_type_code=model_type_code,
            template_id=template_id,
        )

    def get_by_id(self, dataset_id: str) -> DatasetRecord | None:
        """Delegate to :func:`~src.datasets.registry.get_dataset_by_id`."""
        return get_dataset_by_id(dataset_id)

    def list_all(self) -> list[DatasetRecord]:
        """Delegate to :func:`~src.datasets.registry.list_datasets`."""
        return list_datasets()


__all__ = ["DatasetJsonRepository"]
