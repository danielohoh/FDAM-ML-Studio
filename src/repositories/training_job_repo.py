"""TrainingJobRepository Protocol — the single contract for training job persistence.

Both the JSON-file backend and the PostgreSQL backend implement this Protocol.
Callers import from here; they never depend on a concrete implementation directly.

Usage::

    from src.repositories import get_training_job_repository
    repo = get_training_job_repository()        # honours STORAGE_BACKEND env var
    job  = repo.create_job(dataset_id=..., model_name=..., ...)
    job  = repo.update_job("tj_20260605_0001", status="running", started_at="...")
    job  = repo.get_by_id("tj_20260605_0001")
    jobs = repo.list_all(newest_first=True)

Verification::

    >>> from src.repositories.training_job_repo import TrainingJobRepository
    >>> TrainingJobRepository.__name__
    'TrainingJobRepository'
"""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from src.jobs.job_registry import TrainingJobRecord


@runtime_checkable
class TrainingJobRepository(Protocol):
    """Structural interface for Training Job persistence backends.

    All methods are **synchronous** to match the existing Phase 1-3 call chain.

    Implementors:
        - :class:`~src.repositories.json.training_job_json_repo.TrainingJobJsonRepository`
        - :class:`~src.repositories.postgres.training_job_pg_repo.TrainingJobPgRepository`
    """

    def create_job(
        self,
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
        """Create a new training job record with ``status="pending"`` and persist it.

        There is no deduplication — every call produces a brand-new record.

        Args:
            workspace_id: Optional workspace context (Phase 6-G).
            company_id:   Optional company context (Phase 6-G).
            brand_id:     Optional brand context (Phase 6-G).
            model_type_code: Optional model type reference (Phase 6-G).
            template_id:  Optional feature template reference (Phase 6-G).

        Returns:
            The newly created :class:`~src.jobs.job_registry.TrainingJobRecord`.
        """
        ...

    def update_job(self, job_id: str, **patch: Any) -> TrainingJobRecord:
        """Apply ``patch`` key/value pairs to an existing job record in-place.

        Args:
            job_id: The job ID to update (e.g. ``"tj_20260605_0001"``).
            **patch: Field/value pairs to overwrite.  Common keys:
                ``status``, ``started_at``, ``finished_at``,
                ``error_message``, ``result_model_name``, ``result_version``,
                ``metrics_summary``.

        Returns:
            The updated :class:`~src.jobs.job_registry.TrainingJobRecord`.

        Raises:
            KeyError: If ``job_id`` is not found.
        """
        ...

    def get_by_id(self, job_id: str) -> TrainingJobRecord | None:
        """Return the :class:`TrainingJobRecord` for ``job_id``, or ``None``."""
        ...

    def list_all(self, *, newest_first: bool = True) -> list[TrainingJobRecord]:
        """Return all training jobs.

        Args:
            newest_first: When ``True`` (default), newest jobs are first.
        """
        ...


__all__ = ["TrainingJobRepository"]
