"""Domain constants for FDAM ML Studio.

Import-time defaults that do not depend on runtime configuration. Anything
that varies per environment lives in `settings.py` instead.

All constants are derived from docs/spec.md (sections 4, 5, 13, 17, 19, 20, 26).
"""
from __future__ import annotations

# ─── Application version (mirror of pyproject.toml [project].version) ───
APP_VERSION = "0.1.0"

# ─── Task Types ─────────────────────────────────────────────────────────
TASK_CLASSIFICATION = "classification"
TASK_REGRESSION = "regression"
TASK_ANOMALY = "anomaly"
TASK_CLUSTERING = "clustering"
SUPPORTED_TASKS = [TASK_CLASSIFICATION, TASK_REGRESSION, TASK_ANOMALY]

# ─── Model Keys (classification) ────────────────────────────────────────
MODEL_LOGISTIC_REGRESSION = "logistic_regression"
MODEL_RANDOM_FOREST = "random_forest"
MODEL_LIGHTGBM = "lightgbm"
MODEL_XGBOOST = "xgboost"
MODEL_CATBOOST = "catboost"

# ─── Model Keys (regression) ────────────────────────────────────────────
MODEL_LINEAR_REGRESSION = "linear_regression"

# ─── Model Keys (anomaly) ───────────────────────────────────────────────
MODEL_ISOLATION_FOREST = "isolation_forest"
MODEL_LOF = "local_outlier_factor"
MODEL_ONE_CLASS_SVM = "one_class_svm"

# ─── Model deployment status ────────────────────────────────────────────
STATUS_EXPERIMENT = "experiment"
STATUS_STAGING = "staging"
STATUS_PRODUCTION = "production"
STATUS_ARCHIVED = "archived"

# ─── Training job status ────────────────────────────────────────────────
JOB_PENDING = "pending"
JOB_RUNNING = "running"
JOB_SUCCESS = "success"
JOB_FAILED = "failed"
JOB_CANCELED = "canceled"

# ─── Primary metrics (classification) ───────────────────────────────────
METRIC_F1 = "f1"
METRIC_RECALL = "recall"
METRIC_PRECISION = "precision"
METRIC_ROC_AUC = "roc_auc"
METRIC_ACCURACY = "accuracy"

# ─── Primary metrics (regression) ───────────────────────────────────────
METRIC_MAE = "mae"
METRIC_MSE = "mse"
METRIC_RMSE = "rmse"
METRIC_R2 = "r2"

# ─── Default values ─────────────────────────────────────────────────────
DEFAULT_TEST_RATIO = 0.2
DEFAULT_RANDOM_STATE = 42
DEFAULT_THRESHOLD = 0.5
DEFAULT_TRAIN_RATIO = 0.8
MIN_ROWS_WARNING = 100
IMBALANCE_WARNING_THRESHOLD = 0.10

# ─── Supported task to models mapping ───────────────────────────────────
CLASSIFICATION_MODELS = [
    MODEL_LOGISTIC_REGRESSION,
    MODEL_RANDOM_FOREST,
    MODEL_LIGHTGBM,
    MODEL_XGBOOST,
    MODEL_CATBOOST,
]
REGRESSION_MODELS = [
    MODEL_RANDOM_FOREST,
    MODEL_LIGHTGBM,
    MODEL_XGBOOST,
    MODEL_CATBOOST,
    MODEL_LINEAR_REGRESSION,
]
ANOMALY_MODELS = [
    MODEL_ISOLATION_FOREST,
    MODEL_LOF,
    MODEL_ONE_CLASS_SVM,
]

# ─── Metadata filenames ─────────────────────────────────────────────────
DATASETS_REGISTRY_FILE = "datasets.json"
TRAINING_JOBS_FILE = "training_jobs.json"
MODEL_REGISTRY_FILE = "model_registry.json"
PREDICTION_LOGS_FILE = "prediction_logs.jsonl"

# ─── File limits ────────────────────────────────────────────────────────
MAX_UPLOAD_SIZE_MB = 100
ALLOWED_EXTENSIONS = [".csv"]

# ─── Missing value fill ─────────────────────────────────────────────────
NUMERIC_FILL_STRATEGY = "median"
CATEGORICAL_FILL_VALUE = "UNKNOWN"

# ─── Model version prefix ───────────────────────────────────────────────
VERSION_PREFIX = "v"

# ─── Sample predictions count ───────────────────────────────────────────
SAMPLE_PREDICTIONS_COUNT = 100

__all__ = [
    "ALLOWED_EXTENSIONS",
    "ANOMALY_MODELS",
    "APP_VERSION",
    "CATEGORICAL_FILL_VALUE",
    # Task-to-models maps
    "CLASSIFICATION_MODELS",
    # Metadata filenames
    "DATASETS_REGISTRY_FILE",
    "DEFAULT_RANDOM_STATE",
    # Default values
    "DEFAULT_TEST_RATIO",
    "DEFAULT_THRESHOLD",
    "DEFAULT_TRAIN_RATIO",
    "IMBALANCE_WARNING_THRESHOLD",
    "JOB_CANCELED",
    "JOB_FAILED",
    # Job status
    "JOB_PENDING",
    "JOB_RUNNING",
    "JOB_SUCCESS",
    # File limits
    "MAX_UPLOAD_SIZE_MB",
    "METRIC_ACCURACY",
    # Classification metrics
    "METRIC_F1",
    # Regression metrics
    "METRIC_MAE",
    "METRIC_MSE",
    "METRIC_PRECISION",
    "METRIC_R2",
    "METRIC_RECALL",
    "METRIC_RMSE",
    "METRIC_ROC_AUC",
    "MIN_ROWS_WARNING",
    "MODEL_CATBOOST",
    # Anomaly models
    "MODEL_ISOLATION_FOREST",
    "MODEL_LIGHTGBM",
    # Regression model
    "MODEL_LINEAR_REGRESSION",
    "MODEL_LOF",
    # Classification models
    "MODEL_LOGISTIC_REGRESSION",
    "MODEL_ONE_CLASS_SVM",
    "MODEL_RANDOM_FOREST",
    "MODEL_REGISTRY_FILE",
    "MODEL_XGBOOST",
    # Missing value strategy
    "NUMERIC_FILL_STRATEGY",
    "PREDICTION_LOGS_FILE",
    "REGRESSION_MODELS",
    # Sampling
    "SAMPLE_PREDICTIONS_COUNT",
    "STATUS_ARCHIVED",
    # Deployment status
    "STATUS_EXPERIMENT",
    "STATUS_PRODUCTION",
    "STATUS_STAGING",
    "SUPPORTED_TASKS",
    "TASK_ANOMALY",
    # Task types
    "TASK_CLASSIFICATION",
    "TASK_CLUSTERING",
    "TASK_REGRESSION",
    "TRAINING_JOBS_FILE",
    # Versioning
    "VERSION_PREFIX",
]
