// Dataset domain types — mirrors Phase 2-B-1 backend response schemas exactly.

export interface DatasetListItem {
  dataset_id: string       // "ds_20260603_0001"
  dataset_name: string
  source_type: string      // "csv"
  row_count: number
  column_count: number
  created_at: string       // ISO 8601 KST
}

export interface DatasetDetail extends DatasetListItem {
  source_path: string
  original_filename: string
  file_hash: string              // SHA-256, 64 chars
  schema_json: Record<string, string>    // { col_name: dtype }
  missing_summary: Record<string, number> // { col_name: missing_ratio 0-1 }
  created_by: string
}

export interface DatasetPreview {
  dataset_id: string
  dataset_name: string
  row_count: number
  preview_limit: number
  columns: string[]
  rows: Record<string, unknown>[]
}

export type DatasetTask = 'classification' | 'regression' | 'anomaly'

export interface UploadPayload {
  file: File
  dataset_name: string
  task: DatasetTask
  target?: string
}

export const TASK_LABEL: Record<DatasetTask, string> = {
  classification: '분류 (Classification)',
  regression: '회귀 (Regression)',
  anomaly: '이상 감지 (Anomaly)',
}

export const PREVIEW_LIMITS = [10, 30, 50] as const
export type PreviewLimit = (typeof PREVIEW_LIMITS)[number]
