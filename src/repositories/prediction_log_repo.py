"""PredictionLogRepository Protocol — the single contract for prediction log persistence.

Both the JSON-file (JSONL) backend and the PostgreSQL backend implement this Protocol.
Callers import from here; they never depend on a concrete implementation directly.

Usage::

    from src.repositories import get_prediction_log_repository
    repo = get_prediction_log_repository()        # honours STORAGE_BACKEND env var
    repo.append(entry)
    entries = repo.list_all(limit=100, newest_first=True)
    entry   = repo.get_by_request_id("req_20260605_100000_000001")

Verification::

    >>> from src.repositories.prediction_log_repo import PredictionLogRepository
    >>> PredictionLogRepository.__name__
    'PredictionLogRepository'
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from src.serving.prediction_logger import PredictionLogEntry


@runtime_checkable
class PredictionLogRepository(Protocol):
    """Structural interface for Prediction Log persistence backends.

    All methods are **synchronous** to match the existing Phase 1-3 call chain.
    The log is **append-only**: records are inserted once and never mutated.

    Implementors:
        - :class:`~src.repositories.json.prediction_log_json_repo.PredictionLogJsonRepository`
        - :class:`~src.repositories.postgres.prediction_log_pg_repo.PredictionLogPgRepository`
    """

    def append(self, entry: PredictionLogEntry) -> None:
        """Persist a new :class:`~src.serving.prediction_logger.PredictionLogEntry`.

        The entry is treated as immutable after creation — no update operations
        exist on prediction logs.  The ``request_id`` field must be unique; callers
        (i.e. :func:`~src.serving.prediction_logger.log_prediction`) are responsible
        for generating a unique ID before calling this method.

        Args:
            entry: A fully constructed :class:`PredictionLogEntry`.
        """
        ...

    def list_all(
        self,
        limit: int | None = None,
        newest_first: bool = True,
    ) -> list[PredictionLogEntry]:
        """Return prediction log entries ordered by time.

        Args:
            limit:        Maximum number of entries to return.  ``None`` returns all.
            newest_first: When ``True`` (default), newest entries are first.

        Returns:
            A list of :class:`PredictionLogEntry` instances.  Returns an empty
            list when no records exist.
        """
        ...

    def get_by_request_id(self, request_id: str) -> PredictionLogEntry | None:
        """Return the :class:`PredictionLogEntry` for ``request_id``, or ``None``.

        Args:
            request_id: The unique request identifier (e.g. ``"req_20260605_100000_000001"``).

        Returns:
            A :class:`PredictionLogEntry` if found, otherwise ``None``.
        """
        ...


__all__ = ["PredictionLogRepository"]
