// Training Job domain types — mirrors Phase 2-B-2 backend response schemas exactly.

export type TrainingTask = 'classification' | 'regression' | 'anomaly'

export type JobStatus = 'pending' | 'running' | 'success' | 'failed'

export interface MetricsSummary {
  primary_metric: string
  primary_value: number
  all_metrics: Record<string, number>
  promoted: boolean
}

// ── GET /training/jobs list item ──────────────────────────────────────────────
export interface TrainingJobListItem {
  job_id: string              // "tj_20260603_0001"
  dataset_id: string          // "ds_20260603_0001"
  model_name: string
  task: TrainingTask
  status: JobStatus
  created_at: string          // ISO 8601 KST
  finished_at: string | null
  result_model_name: string | null
  result_version: string | null
}

// ── GET /training/jobs/{job_id} + POST response ───────────────────────────────
export interface TrainingJobDetail {
  job_id: string
  dataset_id: string
  model_name: string
  task: TrainingTask
  target: string | null
  selected_models: string[]
  primary_metric: string | null
  threshold: number
  promote: boolean
  status: JobStatus
  created_at: string
  started_at: string | null
  finished_at: string | null
  error_message: string | null
  result_model_name: string | null
  result_version: string | null
  metrics_summary: MetricsSummary | null
  // Phase 6-G: optional workspace context
  workspace_id?: string | null
  company_id?: string | null
  brand_id?: string | null
  model_type_code?: string | null
  template_id?: string | null
}

// ── POST /training/jobs request body ─────────────────────────────────────────
export interface TrainingJobRequest {
  dataset_id: string
  model_name: string
  task: TrainingTask
  target?: string
  models?: string[]
  primary_metric?: string
  threshold?: number
  promote?: boolean
  // Phase 6-G: optional workspace context
  workspace_id?: string
  company_id?: string
  brand_id?: string
  model_type_code?: string
  template_id?: string
}

// ── Status display helpers ────────────────────────────────────────────────────
export const STATUS_LABEL: Record<JobStatus, string> = {
  pending: '대기 중',
  running: '실행 중',
  success: '완료',
  failed: '실패',
}

export type StatusBadgeVariant = 'success' | 'warning' | 'danger' | 'info' | 'neutral'

export const STATUS_VARIANT: Record<JobStatus, StatusBadgeVariant> = {
  pending: 'neutral',
  running: 'info',
  success: 'success',
  failed: 'danger',
}

// ── Task labels ───────────────────────────────────────────────────────────────
export const TASK_LABEL: Record<TrainingTask, string> = {
  classification: '분류 (Classification)',
  regression: '회귀 (Regression)',
  anomaly: '이상 감지 (Anomaly)',
}

export const TASK_BADGE_LABEL: Record<TrainingTask, string> = {
  classification: '분류',
  regression: '회귀',
  anomaly: '이상 감지',
}

// ── Models available per task ─────────────────────────────────────────────────
export const TASK_MODELS: Record<TrainingTask, string[]> = {
  classification: [
    'logistic_regression',
    'random_forest',
    'lightgbm',
    'xgboost',
    'catboost',
  ],
  regression: ['random_forest', 'lightgbm', 'xgboost', 'catboost'],
  anomaly: ['isolation_forest', 'local_outlier_factor'],
}

export const MODEL_LABEL: Record<string, string> = {
  logistic_regression: 'Logistic Regression',
  random_forest: 'Random Forest',
  lightgbm: 'LightGBM',
  xgboost: 'XGBoost',
  catboost: 'CatBoost',
  isolation_forest: 'Isolation Forest',
  local_outlier_factor: 'Local Outlier Factor',
}

// ── Primary metrics per task ──────────────────────────────────────────────────
export const TASK_METRICS: Record<TrainingTask, string[]> = {
  classification: ['f1', 'recall', 'precision', 'accuracy'],
  regression: ['rmse', 'mae', 'r2'],
  anomaly: [],
}

// Metrics shown in detail view per task
export const TASK_DISPLAY_METRICS: Record<TrainingTask, string[]> = {
  classification: ['f1', 'precision', 'recall', 'accuracy'],
  regression: ['rmse', 'mae', 'r2'],
  anomaly: ['anomaly_ratio', 'anomaly_count'],
}

export const METRIC_LABEL: Record<string, string> = {
  f1: 'F1 Score',
  recall: 'Recall',
  precision: 'Precision',
  accuracy: 'Accuracy',
  rmse: 'RMSE',
  mae: 'MAE',
  r2: 'R²',
  anomaly_ratio: 'Anomaly Ratio',
  anomaly_count: 'Detected Anomalies',
  roc_auc: 'ROC AUC',
}
