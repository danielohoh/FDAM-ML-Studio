"""Model versioning: generate sequential version strings per model name.

Versions follow the pattern ``v1``, ``v2``, ``v3``, … The sequence is
determined by inspecting existing records in the model registry, not from
the filesystem, so it is consistent even if model directories are deleted.

Verification:
    >>> from src.registry.versioning import get_next_version
    >>> get_next_version("my_model", [])
    'v1'
    >>> get_next_version("my_model", [{"model_name": "my_model", "version": "v1"}])
    'v2'
"""
from __future__ import annotations

from contextlib import suppress

from src.config.constants import VERSION_PREFIX


# ─── Versioning ──────────────────────────────────────────────────────────
def get_next_version(
    model_name: str,
    existing_records: list[dict],
) -> str:
    """Return the next version string for ``model_name``.

    Args:
        model_name:       The model name to look up (case-sensitive).
        existing_records: Raw record dicts already in the registry.
                          Only records whose ``model_name`` matches are
                          considered; all others are ignored.

    Returns:
        A version string of the form ``v{n}`` where ``n`` is one greater
        than the highest existing version number for ``model_name``.
        Returns ``"v1"`` when no prior versions exist.
    """
    max_seq = 0
    prefix = VERSION_PREFIX  # "v"
    for rec in existing_records:
        if rec.get("model_name") != model_name:
            continue
        ver: str = rec.get("version", "")
        if ver.startswith(prefix):
            with suppress(ValueError):
                seq = int(ver[len(prefix):])
                max_seq = max(max_seq, seq)
    return f"{prefix}{max_seq + 1}"


__all__ = ["get_next_version"]
