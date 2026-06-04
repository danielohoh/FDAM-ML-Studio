"""FDAM ML Studio — Database layer (Phase 4).

This package provides the SQLAlchemy async engine, session factory, and ORM
models for the PostgreSQL storage backend.

The JSON-file backend (Phase 1-3) is still the default and is unaffected by
importing this package. Switch backends via the ``STORAGE_BACKEND`` environment
variable:

    STORAGE_BACKEND=json      # default — JSON/JSONL files under metadata/
    STORAGE_BACKEND=postgres  # SQLAlchemy async (Phase 4+)

Usage (application code, Phase 4-B+)::

    from src.db.session import get_db_session
    from src.db.models import DatasetORM, TrainingJobORM, ModelVersionORM, PredictionLogORM
"""

from src.db.base import Base
from src.db.models import DatasetORM, ModelVersionORM, PredictionLogORM, TrainingJobORM
from src.db.session import AsyncSessionLocal, engine, get_db_session

__all__ = [
    "AsyncSessionLocal",
    "Base",
    "DatasetORM",
    "ModelVersionORM",
    "PredictionLogORM",
    "TrainingJobORM",
    "engine",
    "get_db_session",
]
