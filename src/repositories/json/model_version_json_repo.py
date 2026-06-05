"""JSON-file backed ModelVersionRepository implementation.

Delegates every call directly to the existing Phase 1 module
(:mod:`src.registry.model_registry`).  No logic is duplicated here — this
class is purely a structural adapter that makes the JSON backend satisfy the
:class:`~src.repositories.model_version_repo.ModelVersionRepository` Protocol.

Because the underlying module is not modified, all existing tests (Phase 1-E,
Phase 2-B-3) continue to pass unchanged.

Verification::

    >>> from src.repositories.json.model_version_json_repo import ModelVersionJsonRepository
    >>> from src.repositories.model_version_repo import ModelVersionRepository
    >>> isinstance(ModelVersionJsonRepository(), ModelVersionRepository)
    True
"""
from __future__ import annotations

from src.registry.model_registry import (
    ModelRecord,
    _append_record,
    get_model,
    list_model_versions,
    list_models,
)
from src.registry.model_registry import (
    archive_model as _archive_model,
)
from src.registry.model_registry import (
    promote_to_production as _promote_to_production,
)


class ModelVersionJsonRepository:
    """Thin wrapper around the JSON-file Model Registry.

    All storage is backed by ``metadata/model_registry.json``.
    Satisfies the :class:`~src.repositories.model_version_repo.ModelVersionRepository`
    Protocol without inheriting from it.
    """

    def save(self, record: ModelRecord) -> ModelRecord:
        """Delegate to :func:`~src.registry.model_registry._append_record`."""
        _append_record(record)
        return record

    def get_by_name_version(
        self, model_name: str, version: str
    ) -> ModelRecord | None:
        """Delegate to :func:`~src.registry.model_registry.get_model`."""
        return get_model(model_name, version)

    def list_all(self) -> list[ModelRecord]:
        """Delegate to :func:`~src.registry.model_registry.list_models`."""
        return list_models()

    def list_by_name(self, model_name: str) -> list[ModelRecord]:
        """Delegate to :func:`~src.registry.model_registry.list_model_versions`."""
        return list_model_versions(model_name)

    def promote_to_production(
        self, model_name: str, version: str
    ) -> ModelRecord:
        """Delegate to :func:`~src.registry.model_registry.promote_to_production`."""
        return _promote_to_production(model_name, version)

    def archive(self, model_name: str, version: str) -> ModelRecord:
        """Delegate to :func:`~src.registry.model_registry.archive_model`."""
        return _archive_model(model_name, version)


__all__ = ["ModelVersionJsonRepository"]
