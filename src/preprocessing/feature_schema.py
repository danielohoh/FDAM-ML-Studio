"""Feature schema: final record of what columns were used in preprocessing.

:class:`FeatureSchema` is produced after the full preprocessing pipeline
(cleaner → encoder → leakage check) and persisted alongside the model in
``models/{name}/{version}/features.json``.

It provides everything needed to reproduce the same feature set at
prediction time — and is also the primary input for the future
Model Registry entry.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FeatureSchema:
    """Summary of features produced by the preprocessing pipeline.

    Attributes:
        numeric_features:    Feature columns that remain numeric after imputation.
        categorical_features: Feature columns that were encoded from categorical.
        excluded_features:   Columns removed before training (target +
                             user-excluded + datetime dropped).
        leakage_warnings:    Warning messages from :func:`~src.preprocessing
                             .leakage_checker.check_leakage`; empty when clean.
        total_feature_count: ``len(numeric_features) + len(categorical_features)``.
    """

    numeric_features: list[str] = field(default_factory=list)
    categorical_features: list[str] = field(default_factory=list)
    excluded_features: list[str] = field(default_factory=list)
    leakage_warnings: list[str] = field(default_factory=list)
    total_feature_count: int = 0

    def __post_init__(self) -> None:
        """Auto-compute total_feature_count if not provided explicitly."""
        if self.total_feature_count == 0:
            self.total_feature_count = len(self.numeric_features) + len(
                self.categorical_features
            )

    def to_dict(self) -> dict:
        """Serialize to a plain dict for JSON storage."""
        return {
            "numeric_features": self.numeric_features,
            "categorical_features": self.categorical_features,
            "excluded_features": self.excluded_features,
            "leakage_warnings": self.leakage_warnings,
            "total_feature_count": self.total_feature_count,
        }

    @classmethod
    def from_dict(cls, data: dict) -> FeatureSchema:
        """Deserialize from a plain dict (e.g. loaded from features.json)."""
        return cls(
            numeric_features=data.get("numeric_features", []),
            categorical_features=data.get("categorical_features", []),
            excluded_features=data.get("excluded_features", []),
            leakage_warnings=data.get("leakage_warnings", []),
            total_feature_count=data.get("total_feature_count", 0),
        )


__all__ = ["FeatureSchema"]
