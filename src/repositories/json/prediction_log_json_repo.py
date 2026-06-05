"""JSON-file (JSONL) backed PredictionLogRepository implementation.

Writes each log entry as one JSON line to ``metadata/prediction_logs.jsonl``
(append-only).  Reading is done by scanning all lines in order.

This implementation preserves the exact file format that existed before
Phase 4-E, so all existing tests and tooling that read the JSONL file
directly continue to work without modification.

Verification::

    >>> from src.repositories.json.prediction_log_json_repo import PredictionLogJsonRepository
    >>> from src.repositories.prediction_log_repo import PredictionLogRepository
    >>> isinstance(PredictionLogJsonRepository(), PredictionLogRepository)
    True
"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from src.config.constants import PREDICTION_LOGS_FILE
from src.config.settings import get_settings
from src.serving.prediction_logger import PredictionLogEntry


def _log_path() -> Path:
    return get_settings().METADATA_DIR / PREDICTION_LOGS_FILE


class PredictionLogJsonRepository:
    """JSONL-file backed PredictionLogRepository.

    All storage is backed by ``metadata/prediction_logs.jsonl``.
    Satisfies the :class:`~src.repositories.prediction_log_repo.PredictionLogRepository`
    Protocol without inheriting from it.
    """

    def append(self, entry: PredictionLogEntry) -> None:
        """Append ``entry`` as one JSON line to the JSONL log file."""
        log_file = _log_path()
        log_file.parent.mkdir(parents=True, exist_ok=True)
        with log_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")

    def list_all(
        self,
        limit: int | None = None,
        newest_first: bool = True,
    ) -> list[PredictionLogEntry]:
        """Return all entries from the JSONL file.

        The file is written oldest-first (append-only), so newest-first
        requires reversing the list.  Malformed lines are silently skipped.
        """
        path = _log_path()
        if not path.exists():
            return []

        raw_lines = [line.strip() for line in path.read_text("utf-8").splitlines() if line.strip()]
        entries: list[PredictionLogEntry] = []
        for line in raw_lines:
            try:
                data = json.loads(line)
                entries.append(PredictionLogEntry(**data))
            except Exception:
                continue

        if newest_first:
            entries = list(reversed(entries))
        if limit is not None:
            entries = entries[:limit]
        return entries

    def get_by_request_id(self, request_id: str) -> PredictionLogEntry | None:
        """Scan the JSONL file for an entry matching ``request_id``."""
        path = _log_path()
        if not path.exists():
            return None

        for line in path.read_text("utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
                if data.get("request_id") == request_id:
                    return PredictionLogEntry(**data)
            except Exception:
                continue
        return None


__all__ = ["PredictionLogJsonRepository"]
