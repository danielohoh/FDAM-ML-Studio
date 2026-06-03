"""CSV loader with extension, size, and encoding-fallback validation.

Exposes ``load_csv`` plus a focused exception hierarchy so callers can
distinguish encoding, size, and emptiness failures without parsing
error strings. Limits and encodings are sourced from
:mod:`src.config.settings` and :mod:`src.config.constants`.

Verification:
    >>> from src.datasets.loader import load_csv
    >>> df = load_csv("data/samples/sample_classification.csv")
    >>> df.shape
    (500, 10)
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config.constants import ALLOWED_EXTENSIONS
from src.config.settings import get_settings


# ─── Exceptions ─────────────────────────────────────────────────────────
class FDAMDatasetError(Exception):
    """Base exception for dataset-loading failures in FDAM ML Studio."""


class FDAMEncodingError(FDAMDatasetError):
    """Raised when no candidate encoding could decode the CSV."""


class FDAMEmptyFileError(FDAMDatasetError):
    """Raised when the CSV is zero-byte or contains no parseable rows."""


class FDAMFileSizeError(FDAMDatasetError):
    """Raised when the CSV exceeds ``MAX_UPLOAD_SIZE_MB``."""


# ─── Loader ─────────────────────────────────────────────────────────────
def load_csv(
    file_path: str | Path,
    encoding: str | None = None,
) -> pd.DataFrame:
    """Load a CSV with extension, size, and encoding-fallback checks.

    Args:
        file_path: Path to the CSV file (relative or absolute).
        encoding: Force a specific encoding. When ``None`` (default), try
            ``settings.DEFAULT_ENCODING`` then ``settings.FALLBACK_ENCODING``.

    Returns:
        A :class:`pandas.DataFrame` with the parsed contents.

    Raises:
        FDAMDatasetError: Extension is not in ``ALLOWED_EXTENSIONS``.
        FileNotFoundError: File does not exist on disk.
        FDAMFileSizeError: File exceeds the configured upload limit.
        FDAMEmptyFileError: File parses to an empty DataFrame.
        FDAMEncodingError: No candidate encoding could decode the file.
    """
    path = Path(file_path)
    settings = get_settings()

    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise FDAMDatasetError(
            f"Unsupported file extension '{path.suffix}' for '{path}'. "
            f"Allowed extensions: {ALLOWED_EXTENSIONS}."
        )

    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: '{path}'.")

    if path.stat().st_size == 0:
        raise FDAMEmptyFileError(f"CSV file '{path}' is zero bytes; cannot be parsed.")

    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > settings.MAX_UPLOAD_SIZE_MB:
        raise FDAMFileSizeError(
            f"CSV file '{path}' is {size_mb:.2f} MB, exceeding the "
            f"{settings.MAX_UPLOAD_SIZE_MB} MB upload limit."
        )

    candidates: list[str] = (
        [encoding]
        if encoding is not None
        else list(dict.fromkeys([settings.DEFAULT_ENCODING, settings.FALLBACK_ENCODING]))
    )

    last_unicode_error: UnicodeDecodeError | None = None
    for enc in candidates:
        try:
            df = pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError as exc:
            last_unicode_error = exc
            continue
        except pd.errors.EmptyDataError as exc:
            raise FDAMEmptyFileError(
                f"CSV file '{path}' is empty or has no parseable columns."
            ) from exc

        if df.empty:
            raise FDAMEmptyFileError(f"CSV file '{path}' parsed to zero rows.")

        return df

    raise FDAMEncodingError(
        f"Could not decode CSV file '{path}' with encodings {candidates}. "
        f"Last UnicodeDecodeError: {last_unicode_error}."
    )


__all__ = [
    "FDAMDatasetError",
    "FDAMEmptyFileError",
    "FDAMEncodingError",
    "FDAMFileSizeError",
    "load_csv",
]
