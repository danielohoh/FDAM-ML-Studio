// Model Registry domain types — mirrors Phase 2-B-3 backend response schemas exactly.

export type ModelStatus = 'experiment' | 'staging' | 'production' | 'archived'
export type TrainingTask = 'classification' | 'regression' | 'anomaly'
export type StatusBadgeVariant = 'success' | 'warning' | 'danger' | 'info' | 'neutral'

// ── FeatureSchema (serialized FeatureSchema dataclass) ────────────────────────
export interface FeatureSchema {
  numeric_features: string[]
  categorical_features: string[]
  excluded_features: string[]
  leakage_warnings: string[]
  total_feature_count: number
}

// ── GET /models → ModelSummaryResponse ───────────────────────────────────────
export interface ModelSummary {
  model_name: string
  task: string
  version_count: number
  latest_version: string
  production_version: string | null
  latest_status: string
  latest_created_at: string
  latest_algorithm: string
  latest_primary_metric: string
  latest_primary_value: number
}

// ── GET /models/{model_name} → ModelVersionResponse[] ────────────────────────
export interface ModelVersion {
  model_name: string
  version: string
  task: string
  algorithm: string
  status: string
  primary_metric: string
  primary_value: number
  metrics: Record<string, number>
  model_dir: string
  created_at: string
}

// ── GET /models/{model_name}/{version} → ModelDetailResponse ─────────────────
// Also returned by POST promote / archive
export interface ModelDetail {
  model_name: string
  version: string
  task: string
  algorithm: string
  status: string
  model_dir: string
  primary_metric: string
  primary_value: number
  created_at: string
  metrics: Record<string, number>
  feature_schema: FeatureSchema | Record<string, unknown>
}

// ── Status display helpers ────────────────────────────────────────────────────
export const STATUS_LABEL: Record<ModelStatus, string> = {
  experiment: '실험',
  staging: '스테이징',
  production: 'Production',
  archived: '아카이브',
}

export const STATUS_VARIANT: Record<ModelStatus, StatusBadgeVariant> = {
  experiment: 'info',
  staging: 'warning',
  production: 'success',
  archived: 'neutral',
}

// ── Task display helpers ──────────────────────────────────────────────────────
export const TASK_LABEL: Record<TrainingTask, string> = {
  classification: '분류',
  regression: '회귀',
  anomaly: '이상 감지',
}

// ── Algorithm labels ──────────────────────────────────────────────────────────
export const ALGORITHM_LABEL: Record<string, string> = {
  logistic_regression: 'Logistic Regression',
  random_forest: 'Random Forest',
  lightgbm: 'LightGBM',
  xgboost: 'XGBoost',
  catboost: 'CatBoost',
  linear_regression: 'Linear Regression',
  isolation_forest: 'Isolation Forest',
  local_outlier_factor: 'Local Outlier Factor',
  one_class_svm: 'One-Class SVM',
}

// ── Metric display helpers ────────────────────────────────────────────────────
export const METRIC_LABEL: Record<string, string> = {
  f1: 'F1 Score',
  recall: 'Recall',
  precision: 'Precision',
  accuracy: 'Accuracy',
  roc_auc: 'ROC AUC',
  rmse: 'RMSE',
  mae: 'MAE',
  r2: 'R²',
  mse: 'MSE',
  anomaly_ratio: 'Anomaly Ratio',
  anomaly_count: 'Detected Anomalies',
}

// Metrics to display per task
export const TASK_DISPLAY_METRICS: Record<string, string[]> = {
  classification: ['f1', 'accuracy', 'precision', 'recall', 'roc_auc'],
  regression: ['rmse', 'mae', 'r2'],
  anomaly: ['anomaly_ratio', 'anomaly_count'],
}
