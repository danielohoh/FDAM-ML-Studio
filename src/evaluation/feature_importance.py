"""Feature importance extractor for trained ML models.

Extracts importance scores in a uniform format regardless of the underlying
model type:

- **Tree-based** (RandomForest, LightGBM, XGBoost): ``model.feature_importances_``
- **CatBoost**: ``model.get_feature_importance()``
- **Linear** (LogisticRegression, LinearRegression): ``|model.coef_|`` averaged
  across classes for multi-class models.
- **No importance** (LocalOutlierFactor, OneClassSVM, IsolationForest): returns
  ``None`` so callers can handle it explicitly.

Verification:
    >>> from src.evaluation.feature_importance import get_feature_importance
    >>> get_feature_importance(some_rf_model, ["f1", "f2"]) is not None
    True
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


# ─── Result row ──────────────────────────────────────────────────────────
@dataclass
class FeatureImportanceRow:
    """Single entry in the feature importance ranking.

    Attributes:
        feature:    Column name.
        importance: Normalised importance score in ``[0, 1]``.
        rank:       1-indexed rank (rank 1 = most important).
    """

    feature: str
    importance: float
    rank: int


# ─── Helpers ─────────────────────────────────────────────────────────────
def _build_rows(
    feature_names: list[str],
    importances: np.ndarray,
) -> list[FeatureImportanceRow]:
    """Normalise importances and build ranked :class:`FeatureImportanceRow` list."""
    total = float(importances.sum())
    normed = importances / total if total > 0 else importances
    order = np.argsort(normed)[::-1]  # descending
    rows: list[FeatureImportanceRow] = []
    for rank, idx in enumerate(order, start=1):
        rows.append(
            FeatureImportanceRow(
                feature=feature_names[idx],
                importance=round(float(normed[idx]), 6),
                rank=rank,
            )
        )
    return rows


# ─── Extractor ───────────────────────────────────────────────────────────
def get_feature_importance(
    model,
    feature_names: list[str],
) -> list[FeatureImportanceRow] | None:
    """Extract feature importances from a fitted model.

    Args:
        model:         Fitted estimator.
        feature_names: Ordered list of feature column names used during
                       training (must match the columns in ``X_train``).

    Returns:
        A ranked list of :class:`FeatureImportanceRow`, or ``None`` when the
        model does not expose importance information (e.g. LOF, OneClassSVM).
    """
    # ── tree-based / gradient-boosting (sklearn, LightGBM, XGBoost) ─────
    if hasattr(model, "feature_importances_"):
        importances = np.array(model.feature_importances_, dtype=float)
        return _build_rows(feature_names, importances)

    # ── CatBoost ────────────────────────────────────────────────────────
    if hasattr(model, "get_feature_importance"):
        try:
            importances = np.array(model.get_feature_importance(), dtype=float)
            return _build_rows(feature_names, importances)
        except Exception:
            pass

    # ── Linear models (LogisticRegression, LinearRegression) ────────────
    if hasattr(model, "coef_"):
        coef = np.array(model.coef_)
        # multi-class → average absolute coefficient across classes
        importances = np.abs(coef).mean(axis=0) if coef.ndim == 2 else np.abs(coef)
        return _build_rows(feature_names, importances)

    # ── No importance available ──────────────────────────────────────────
    return None


__all__ = [
    "FeatureImportanceRow",
    "get_feature_importance",
]
