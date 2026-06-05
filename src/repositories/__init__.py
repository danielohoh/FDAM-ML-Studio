"""Repository Layer — storage-backend-agnostic persistence interfaces.

Phase 4-B adds the Dataset Repository.
Phase 4-C adds the Training Job Repository.
Phase 4-D adds the Model Version Repository.
Phase 4-E adds the Prediction Log Repository.

Backend selection is controlled by the ``STORAGE_BACKEND`` environment variable
(see :class:`~src.config.settings.Settings`):

- ``STORAGE_BACKEND=json``     (default) → JSON/JSONL files under ``metadata/``
- ``STORAGE_BACKEND=postgres`` → PostgreSQL via synchronous SQLAlchemy

Quick-start::

    from src.repositories import (
        get_dataset_repository,
        get_model_version_repository,
        get_prediction_log_repository,
        get_training_job_repository,
    )

    ds_repo    = get_dataset_repository()           # honouring STORAGE_BACKEND
    job_repo   = get_training_job_repository()
    model_repo = get_model_version_repository()
    log_repo   = get_prediction_log_repository()

Switching backends without code change::

    # JSON (default — backward-compatible)
    STORAGE_BACKEND=json

    # PostgreSQL
    STORAGE_BACKEND=postgres
    SYNC_DATABASE_URL=postgresql+psycopg2://fdam:password@localhost:5432/fdam_ml
"""
from __future__ import annotations

from src.repositories.dataset_repo import DatasetRepository
from src.repositories.model_version_repo import ModelVersionRepository
from src.repositories.prediction_log_repo import PredictionLogRepository
from src.repositories.training_job_repo import TrainingJobRepository


def get_dataset_repository(sync_url: str | None = None) -> DatasetRepository:
    """Return the configured :class:`DatasetRepository` implementation.

    The backend is selected from ``Settings.STORAGE_BACKEND``:

    - ``"json"``     → :class:`~src.repositories.json.dataset_json_repo.DatasetJsonRepository`
    - ``"postgres"`` → :class:`~src.repositories.postgres.dataset_pg_repo.DatasetPgRepository`

    Args:
        sync_url: Override ``Settings.SYNC_DATABASE_URL`` for the PostgreSQL
                  backend.  Useful in tests (e.g. pass ``"sqlite:///:memory:"``).

    Returns:
        A concrete ``DatasetRepository`` instance.

    Raises:
        ValueError: Unknown ``STORAGE_BACKEND`` value.
    """
    from src.config.settings import get_settings

    backend = get_settings().STORAGE_BACKEND.lower().strip()

    if backend == "json":
        from src.repositories.json.dataset_json_repo import DatasetJsonRepository

        return DatasetJsonRepository()

    if backend == "postgres":
        from src.repositories.postgres.dataset_pg_repo import DatasetPgRepository

        return DatasetPgRepository(sync_url=sync_url)

    raise ValueError(
        f"Unknown STORAGE_BACKEND value: {backend!r}. "
        "Expected 'json' or 'postgres'."
    )


def get_training_job_repository(sync_url: str | None = None) -> TrainingJobRepository:
    """Return the configured :class:`TrainingJobRepository` implementation.

    The backend is selected from ``Settings.STORAGE_BACKEND``:

    - ``"json"``     → :class:`~src.repositories.json.training_job_json_repo.TrainingJobJsonRepository`
    - ``"postgres"`` → :class:`~src.repositories.postgres.training_job_pg_repo.TrainingJobPgRepository`

    Args:
        sync_url: Override ``Settings.SYNC_DATABASE_URL`` for the PostgreSQL
                  backend.  Useful in tests (e.g. pass ``"sqlite:///:memory:"``).

    Returns:
        A concrete ``TrainingJobRepository`` instance.

    Raises:
        ValueError: Unknown ``STORAGE_BACKEND`` value.
    """
    from src.config.settings import get_settings

    backend = get_settings().STORAGE_BACKEND.lower().strip()

    if backend == "json":
        from src.repositories.json.training_job_json_repo import TrainingJobJsonRepository

        return TrainingJobJsonRepository()

    if backend == "postgres":
        from src.repositories.postgres.training_job_pg_repo import TrainingJobPgRepository

        return TrainingJobPgRepository(sync_url=sync_url)

    raise ValueError(
        f"Unknown STORAGE_BACKEND value: {backend!r}. "
        "Expected 'json' or 'postgres'."
    )


def get_model_version_repository(sync_url: str | None = None) -> ModelVersionRepository:
    """Return the configured :class:`ModelVersionRepository` implementation.

    The backend is selected from ``Settings.STORAGE_BACKEND``:

    - ``"json"``     → :class:`~src.repositories.json.model_version_json_repo.ModelVersionJsonRepository`
    - ``"postgres"`` → :class:`~src.repositories.postgres.model_version_pg_repo.ModelVersionPgRepository`

    Args:
        sync_url: Override ``Settings.SYNC_DATABASE_URL`` for the PostgreSQL
                  backend.  Useful in tests (e.g. pass ``"sqlite:///:memory:"``).

    Returns:
        A concrete ``ModelVersionRepository`` instance.

    Raises:
        ValueError: Unknown ``STORAGE_BACKEND`` value.
    """
    from src.config.settings import get_settings

    backend = get_settings().STORAGE_BACKEND.lower().strip()

    if backend == "json":
        from src.repositories.json.model_version_json_repo import ModelVersionJsonRepository

        return ModelVersionJsonRepository()

    if backend == "postgres":
        from src.repositories.postgres.model_version_pg_repo import ModelVersionPgRepository

        return ModelVersionPgRepository(sync_url=sync_url)

    raise ValueError(
        f"Unknown STORAGE_BACKEND value: {backend!r}. "
        "Expected 'json' or 'postgres'."
    )


def get_prediction_log_repository(sync_url: str | None = None) -> PredictionLogRepository:
    """Return the configured :class:`PredictionLogRepository` implementation.

    The backend is selected from ``Settings.STORAGE_BACKEND``:

    - ``"json"``     → :class:`~src.repositories.json.prediction_log_json_repo.PredictionLogJsonRepository`
    - ``"postgres"`` → :class:`~src.repositories.postgres.prediction_log_pg_repo.PredictionLogPgRepository`

    Args:
        sync_url: Override ``Settings.SYNC_DATABASE_URL`` for the PostgreSQL
                  backend.  Useful in tests (e.g. pass ``"sqlite:///:memory:"``).

    Returns:
        A concrete ``PredictionLogRepository`` instance.

    Raises:
        ValueError: Unknown ``STORAGE_BACKEND`` value.
    """
    from src.config.settings import get_settings

    backend = get_settings().STORAGE_BACKEND.lower().strip()

    if backend == "json":
        from src.repositories.json.prediction_log_json_repo import PredictionLogJsonRepository

        return PredictionLogJsonRepository()

    if backend == "postgres":
        from src.repositories.postgres.prediction_log_pg_repo import PredictionLogPgRepository

        return PredictionLogPgRepository(sync_url=sync_url)

    raise ValueError(
        f"Unknown STORAGE_BACKEND value: {backend!r}. "
        "Expected 'json' or 'postgres'."
    )


__all__ = [
    "DatasetRepository",
    "ModelVersionRepository",
    "PredictionLogRepository",
    "TrainingJobRepository",
    "get_dataset_repository",
    "get_model_version_repository",
    "get_prediction_log_repository",
    "get_training_job_repository",
]
