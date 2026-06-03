"""Categorical encoder: OrdinalEncoder with unknown-category safety.

Uses :class:`~sklearn.preprocessing.OrdinalEncoder` with
``handle_unknown='use_encoded_value'`` and ``unknown_value=-1`` so that
new categories seen at prediction time are mapped to ``-1`` rather than
raising a ``ValueError``. The fitted encoder is returned in
:class:`EncodeResult` for reuse at prediction time.

Verification:
    >>> from src.datasets.loader import load_csv
    >>> from src.datasets.profiler import profile_dataset
    >>> from src.preprocessing.cleaner import clean_dataframe
    >>> from src.preprocessing.encoder import encode_categoricals
    >>> df = load_csv("data/samples/sample_classification.csv")
    >>> p = profile_dataset(df)
    >>> c = clean_dataframe(df, p, target="sales_drop_next_month")
    >>> r = encode_categoricals(c.df, c.categorical_cols)
    >>> r.encoded_cols
    ['store_id', 'region', 'store_type']
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
from sklearn.preprocessing import OrdinalEncoder


# ─── Result ──────────────────────────────────────────────────────────────
@dataclass
class EncodeResult:
    """Output of :func:`encode_categoricals`.

    Attributes:
        df:             DataFrame with categorical columns replaced by ordinal
                        integer codes (float64, NaN → -1 for unknown).
        encoded_cols:   Names of columns that were encoded.
        encoder:        Fitted :class:`~sklearn.preprocessing.OrdinalEncoder`;
                        ``None`` when ``categorical_cols`` was empty.
        category_maps:  Mapping of ``{column: [category_list]}`` for each
                        encoded column; useful for debugging / documentation.
    """

    df: pd.DataFrame
    encoded_cols: list[str] = field(default_factory=list)
    encoder: OrdinalEncoder | None = None
    category_maps: dict[str, list] = field(default_factory=dict)


# ─── Encoder ─────────────────────────────────────────────────────────────
def encode_categoricals(
    df: pd.DataFrame,
    categorical_cols: list[str],
    *,
    fitted_encoder: OrdinalEncoder | None = None,
) -> EncodeResult:
    """Encode categorical columns with :class:`OrdinalEncoder`.

    Args:
        df:              Feature DataFrame (may contain non-categorical columns
                         too; only ``categorical_cols`` are encoded).
        categorical_cols: Names of columns to encode.  Must exist in ``df``.
        fitted_encoder:  When provided, ``transform`` is called instead of
                         ``fit_transform`` (prediction mode).

    Returns:
        An :class:`EncodeResult` with the encoded DataFrame, the fitted
        encoder, and the category mapping.

    Notes:
        - ``handle_unknown='use_encoded_value'`` with ``unknown_value=-1``
          ensures unseen categories at predict time produce ``-1.0``
          rather than raising.
        - Categorical columns are cast to ``object`` before fitting to
          prevent dtype-inference warnings from scikit-learn.
    """
    actual_cols = [c for c in categorical_cols if c in df.columns]

    if not actual_cols:
        return EncodeResult(df=df.copy(), encoded_cols=[], encoder=None, category_maps={})

    work = df.copy()
    # Force object dtype so sklearn doesn't issue dtype warnings
    work[actual_cols] = work[actual_cols].astype(object)

    if fitted_encoder is not None:
        enc = fitted_encoder
        work[actual_cols] = enc.transform(work[actual_cols])
    else:
        enc = OrdinalEncoder(
            handle_unknown="use_encoded_value",
            unknown_value=-1,
            dtype=float,
        )
        work[actual_cols] = enc.fit_transform(work[actual_cols])

    category_maps: dict[str, list] = {
        col: cats.tolist()
        for col, cats in zip(actual_cols, enc.categories_, strict=True)
    }

    return EncodeResult(
        df=work,
        encoded_cols=actual_cols,
        encoder=enc,
        category_maps=category_maps,
    )


__all__ = [
    "EncodeResult",
    "encode_categoricals",
]
