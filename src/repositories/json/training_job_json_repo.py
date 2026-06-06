"""JSON-file backed TrainingJobRepository implementation.

Delegates every call directly to the existing Phase 1 module
(:mod:`src.jobs.job_registry`).  No logic is duplicated here — this class
is purely a structural adapter that makes the JSON backend satisfy the
:class:`~src.repositories.training_job_repo.TrainingJobRepository` Protocol.

Because the underlying module is not modified, all existing tests (Phase 1,
Phase 2-B-2) continue to pass unchanged.

Verification::

    >>> from src.repositories.json.training_job_json_repo import TrainingJobJsonRepository
    >>> from src.repositories.training_job_repo import TrainingJobRepository
    >>> isinstance(TrainingJobJsonRepository(), TrainingJobRepository)
    True
"""
from __future__ import annotations

from typing import Any

from src.jobs.job_registry import (
    TrainingJobRecord,
    create_job,
    get_job,
    list_jobs,
    update_job,
)


class TrainingJobJsonRepository:
    """Thin wrapper around the JSON-file Training Job Registry.

    All storage is backed by ``metadata/training_jobs.json``.
    Satisfies the :class:`~src.repositories.training_job_repo.TrainingJobRepository`
    Protocol without inheriting from it.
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
        """Delegate to :func:`~src.jobs.job_registry.create_job`."""
        return create_job(
            dataset_id=dataset_id,
            model_name=model_name,
            task=task,
            target=target,
            selected_models=selected_models,
            primary_metric=primary_metric,
            threshold=threshold,
            promote=promote,
            workspace_id=workspace_id,
            company_id=company_id,
            brand_id=brand_id,
            model_type_code=model_type_code,
            template_id=template_id,
        )

    def update_job(self, job_id: str, **patch: Any) -> TrainingJobRecord:
        """Delegate to :func:`~src.jobs.job_registry.update_job`."""
        return update_job(job_id, **patch)

    def get_by_id(self, job_id: str) -> TrainingJobRecord | None:
        """Delegate to :func:`~src.jobs.job_registry.get_job`."""
        return get_job(job_id)

    def list_all(self, *, newest_first: bool = True) -> list[TrainingJobRecord]:
        """Delegate to :func:`~src.jobs.job_registry.list_jobs`."""
        return list_jobs(newest_first=newest_first)


__all__ = ["TrainingJobJsonRepository"]
