"""ModelVersionRepository Protocol — the single contract for model version persistence.

Both the JSON-file backend and the PostgreSQL backend implement this Protocol.
Callers import from here; they never depend on a concrete implementation directly.

Usage::

    from src.repositories import get_model_version_repository
    repo = get_model_version_repository()        # honours STORAGE_BACKEND env var
    record = repo.save(model_record)
    record = repo.get_by_name_version("sales_model", "v1")
    records = repo.list_all()
    records = repo.list_by_name("sales_model")
    record  = repo.promote_to_production("sales_model", "v2")
    record  = repo.archive("sales_model", "v1")

Verification::

    >>> from src.repositories.model_version_repo import ModelVersionRepository
    >>> ModelVersionRepository.__name__
    'ModelVersionRepository'
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from src.registry.model_registry import ModelRecord


@runtime_checkable
class ModelVersionRepository(Protocol):
    """Structural interface for Model Version persistence backends.

    All methods are **synchronous** to match the existing Phase 1-3 call chain.

    Implementors:
        - :class:`~src.repositories.json.model_version_json_repo.ModelVersionJsonRepository`
        - :class:`~src.repositories.postgres.model_version_pg_repo.ModelVersionPgRepository`
    """

    def save(self, record: ModelRecord) -> ModelRecord:
        """Persist a new :class:`~src.registry.model_registry.ModelRecord` and return it.

        The record must already have ``model_name``, ``version``, and all required
        fields populated by the caller (typically :func:`~src.registry.model_saver.save_model`).
        No deduplication is applied — callers are responsible for version uniqueness.

        Args:
            record: A fully constructed :class:`ModelRecord` with status ``experiment``.

        Returns:
            The persisted :class:`ModelRecord` (may be the same object or a copy).
        """
        ...

    def get_by_name_version(
        self, model_name: str, version: str
    ) -> ModelRecord | None:
        """Return the :class:`ModelRecord` for ``(model_name, version)``, or ``None``.

        Args:
            model_name: Human-readable model identifier.
            version:    Version string (e.g. ``"v1"``).

        Returns:
            A :class:`ModelRecord` if found, otherwise ``None``.
        """
        ...

    def list_all(self) -> list[ModelRecord]:
        """Return all registered model versions, oldest first.

        Returns:
            A list of all :class:`ModelRecord` instances ordered by creation time
            (ascending).  Returns an empty list when no records exist.
        """
        ...

    def list_by_name(self, model_name: str) -> list[ModelRecord]:
        """Return all versions of ``model_name``, oldest first.

        Args:
            model_name: Model name to filter by.

        Returns:
            A list of :class:`ModelRecord` instances for ``model_name``, ordered
            oldest-first.  Returns an empty list when ``model_name`` is unknown.
        """
        ...

    def promote_to_production(
        self, model_name: str, version: str
    ) -> ModelRecord:
        """Promote ``version`` to ``production`` and demote the current production.

        If another version of ``model_name`` is currently ``production``, its
        status is atomically changed to ``staging`` before the target is promoted.
        At most one version per ``model_name`` may be ``production`` at any time.

        Args:
            model_name: Model name to operate on.
            version:    Version to promote (e.g. ``"v2"``).

        Returns:
            The updated :class:`ModelRecord` for ``version`` with
            ``status="production"``.

        Raises:
            ValueError: No record found for ``(model_name, version)``.
        """
        ...

    def archive(self, model_name: str, version: str) -> ModelRecord:
        """Set the status of ``version`` to ``archived``.

        The **no-archive-production** policy is enforced at the API layer, not here.
        This method archives regardless of the current status (idempotent on
        already-archived versions).

        Args:
            model_name: Model name.
            version:    Version to archive.

        Returns:
            The updated :class:`ModelRecord` with ``status="archived"``.

        Raises:
            ValueError: No record found for ``(model_name, version)``.
        """
        ...


__all__ = ["ModelVersionRepository"]
