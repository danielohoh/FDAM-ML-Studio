"""Leakage checker: detect potential target-leakage in feature columns.

Leakage occurs when features contain information that would not be
available at prediction time, or when a feature is directly derived from
the target. This module checks for two patterns:

1. **Name overlap** - a feature column name contains the target name
   (or vice-versa) as a substring.
2. **Keyword risk** - a feature column name contains known leakage-
   signal words (e.g. "next", "future", "result", "폐점").

Neither pattern is certain evidence of leakage.  Both produce *warnings*
only — no columns are automatically dropped.

Verification:
    >>> from src.preprocessing.leakage_checker import check_leakage
    >>> r = check_leakage(["next_month_sales", "qscv_score"], "churn")
    >>> r.keyword_risk_cols
    ['next_month_sales']
"""
from __future__ import annotations

from dataclasses import dataclass, field

# ─── Keyword lists ────────────────────────────────────────────────────────
_KEYWORDS_EN: list[str] = [
    "next",
    "future",
    "result",
    "label",
    "actual",
    "closed",
    "outcome",
    "target",
]
_KEYWORDS_KO: list[str] = [
    "다음",
    "미래",
    "결과",
    "실제",
    "폐점",
    "완료",
    "라벨",
]


# ─── Result ──────────────────────────────────────────────────────────────
@dataclass
class LeakageCheckResult:
    """Output of :func:`check_leakage`.

    Attributes:
        has_warnings:     ``True`` if any warning was generated.
        warnings:         Human-readable warning messages.
        high_risk_cols:   Feature columns whose name contains the target name
                          (or vice-versa) as a substring.
        keyword_risk_cols: Feature columns that contain a known leakage keyword.
    """

    has_warnings: bool
    warnings: list[str] = field(default_factory=list)
    high_risk_cols: list[str] = field(default_factory=list)
    keyword_risk_cols: list[str] = field(default_factory=list)


# ─── Helpers ─────────────────────────────────────────────────────────────
def _has_name_overlap(col: str, target: str) -> bool:
    """Return True if col and target share a substring relationship."""
    col_l = col.lower()
    tgt_l = target.lower()
    return tgt_l in col_l or col_l in tgt_l


def _has_keyword(col: str) -> bool:
    """Return True if col contains any leakage keyword."""
    col_l = col.lower()
    for kw in _KEYWORDS_EN:
        if kw in col_l:
            return True
    return any(kw in col for kw in _KEYWORDS_KO)


# ─── Checker ─────────────────────────────────────────────────────────────
def check_leakage(
    feature_cols: list[str],
    target: str,
) -> LeakageCheckResult:
    """Scan feature columns for potential target-leakage signals.

    Args:
        feature_cols: List of feature column names (target already excluded).
        target:       Target column name used for substring matching.

    Returns:
        A :class:`LeakageCheckResult` with categorised warnings.

    Note:
        Warnings are informational only — no columns are removed.
        Pass the result's ``warnings`` list to the user so they can
        decide whether to add columns to ``exclude_cols`` before training.
    """
    high_risk: list[str] = []
    keyword_risk: list[str] = []
    all_warnings: list[str] = []

    for col in feature_cols:
        if _has_name_overlap(col, target):
            high_risk.append(col)
            all_warnings.append(
                f"HIGH RISK: Feature '{col}' has a name overlap with target '{target}'. "
                "This column may cause data leakage. Consider excluding it."
            )
        elif _has_keyword(col):
            keyword_risk.append(col)
            all_warnings.append(
                f"KEYWORD RISK: Feature '{col}' contains a leakage-signal keyword. "
                "Verify this column is available at prediction time."
            )

    return LeakageCheckResult(
        has_warnings=bool(all_warnings),
        warnings=all_warnings,
        high_risk_cols=high_risk,
        keyword_risk_cols=keyword_risk,
    )


__all__ = [
    "LeakageCheckResult",
    "check_leakage",
]
