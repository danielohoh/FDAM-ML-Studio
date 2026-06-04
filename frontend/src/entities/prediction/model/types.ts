// Prediction domain types — mirrors Phase 2-B-4 backend response schemas exactly.

// ── POST /predict/{model_name} request ───────────────────────────────────────
export interface PredictRequest {
  input_data: Record<string, unknown>   // Feature key-value pairs
  version?: string                      // Specific version; omit to use production
  threshold?: number                    // Override classification threshold (0.0-1.0)
  log?: boolean                         // Log prediction (default: true)
  caller?: string                       // Caller identifier (default: "frontend")
}

// ── POST /predict/{model_name} response (PredictResponse) ────────────────────
export interface PredictResult {
  model_name: string
  version: string
  task: string                          // "classification" | "regression" | "anomaly"
  prediction: number                    // int (classification/anomaly) or float (regression)
  prediction_label: string | null       // Human-readable label (classification/anomaly)
  probability: number | null            // Positive-class probability (binary classification)
  score: number | null                  // Anomaly score (anomaly models)
  threshold: number | null              // Echoes request.threshold if provided; else null
  latency_ms: number
  request_id: string | null             // Populated only when log=true
  warnings: string[]
}

// ── POST /predict/{model_name}/batch payload (multipart/form-data) ────────────
export interface BatchPredictPayload {
  file: File
  version?: string
  threshold?: number
  save_output?: boolean                 // Save enriched CSV to disk (default: false)
  log?: boolean                         // Log batch summary (default: true)
  caller?: string
}

// ── POST /predict/{model_name}/batch response (BatchPredictResponse) ──────────
export interface BatchPredictResult {
  model_name: string
  version: string
  n_rows: number
  output_path: string | null            // Absolute path to saved CSV (null if save_output=false)
  preview: Record<string, unknown>[]   // First 5 rows of enriched DataFrame
}

// ── Columns appended to batch result CSV ─────────────────────────────────────
// prediction, prediction_label, prediction_probability, prediction_score,
// model_name, model_version, predicted_at

// ── Helper: columns that are prediction-related (for table highlight) ─────────
export const PREDICTION_HIGHLIGHT_COLS = new Set([
  'prediction',
  'prediction_label',
  'prediction_probability',
  'prediction_score',
  'model_name',
  'model_version',
  'predicted_at',
])
