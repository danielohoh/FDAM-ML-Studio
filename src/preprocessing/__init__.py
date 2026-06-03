"""FDAM ML Studio - preprocessing package.

Public API for the Phase 1-C preprocessing layer:

  Cleaner:         clean_dataframe, CleanConfig, CleanResult
  Encoder:         encode_categoricals, EncodeResult
  Splitter:        split_dataset, SplitResult
  Leakage Checker: check_leakage, LeakageCheckResult
  Feature Schema:  FeatureSchema
"""
from __future__ import annotations

from src.preprocessing.cleaner import CleanConfig, CleanResult, clean_dataframe
from src.preprocessing.encoder import EncodeResult, encode_categoricals
from src.preprocessing.feature_schema import FeatureSchema
from src.preprocessing.leakage_checker import LeakageCheckResult, check_leakage
from src.preprocessing.splitter import SplitResult, split_dataset

__all__ = [
    # cleaner
    "CleanConfig",
    "CleanResult",
    # encoder
    "EncodeResult",
    # feature schema
    "FeatureSchema",
    # leakage checker
    "LeakageCheckResult",
    # splitter
    "SplitResult",
    "check_leakage",
    "clean_dataframe",
    "encode_categoricals",
    "split_dataset",
]
