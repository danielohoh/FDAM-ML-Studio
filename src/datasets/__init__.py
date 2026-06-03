"""FDAM ML Studio - datasets package.

Public API for the Phase 1-B dataset layer:

  Loader:    load_csv, FDAMDatasetError, FDAMEmptyFileError,
             FDAMEncodingError, FDAMFileSizeError
  Profiler:  profile_dataset, DatasetProfile, ColumnProfile
  Validator: validate_dataset, ValidationResult
  Registry:  register_dataset, get_dataset_by_id, list_datasets,
             DatasetRecord
"""
from __future__ import annotations

from src.datasets.loader import (
    FDAMDatasetError,
    FDAMEmptyFileError,
    FDAMEncodingError,
    FDAMFileSizeError,
    load_csv,
)
from src.datasets.profiler import (
    ColumnProfile,
    DatasetProfile,
    profile_dataset,
)
from src.datasets.registry import (
    DatasetRecord,
    get_dataset_by_id,
    list_datasets,
    register_dataset,
)
from src.datasets.validator import (
    ValidationResult,
    validate_dataset,
)

__all__ = [
    # loader
    "FDAMDatasetError",
    "FDAMEmptyFileError",
    "FDAMEncodingError",
    "FDAMFileSizeError",
    "load_csv",
    # profiler
    "ColumnProfile",
    "DatasetProfile",
    "profile_dataset",
    # registry
    "DatasetRecord",
    "get_dataset_by_id",
    "list_datasets",
    "register_dataset",
    # validator
    "ValidationResult",
    "validate_dataset",
]
