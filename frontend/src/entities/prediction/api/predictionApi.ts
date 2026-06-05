import apiClient, { type ApiResponse, getApiBaseUrl, getApiKey } from '@/shared/api/client'
import type { BatchPredictPayload, BatchPredictResult, PredictRequest, PredictResult } from '../model/types'

// ── Helper: extract backend error detail from raw 400/other responses ─────────
function extractDetail(error: unknown): string | null {
  const detail = (error as { response?: { data?: { detail?: string } } })
    ?.response?.data?.detail
  return typeof detail === 'string' ? detail : null
}

// ── POST /predict/{model_name} ────────────────────────────────────────────────
export async function predictSingle(
  modelName: string,
  payload: PredictRequest,
): Promise<PredictResult> {
  try {
    const r = await apiClient.post<ApiResponse<PredictResult>>(
      `/predict/${encodeURIComponent(modelName)}`,
      payload,
    )
    if (!r.data.data) throw new Error('예측에 실패했습니다.')
    return r.data.data
  } catch (error) {
    // Surface raw 400 error detail (FDAMPredictionError) as clean Error
    const detail = extractDetail(error)
    if (detail) throw new Error(detail)
    throw error
  }
}

// ── POST /predict/{model_name}/batch ──────────────────────────────────────────
export async function predictBatch(
  modelName: string,
  payload: BatchPredictPayload,
): Promise<BatchPredictResult> {
  const fd = new FormData()
  fd.append('file', payload.file)
  if (payload.version) fd.append('version', payload.version)
  if (payload.threshold !== undefined && payload.threshold !== null) {
    fd.append('threshold', String(payload.threshold))
  }
  fd.append('save_output', String(payload.save_output ?? false))
  fd.append('log', String(payload.log ?? true))
  fd.append('caller', payload.caller ?? 'frontend')

  try {
    const r = await apiClient.post<ApiResponse<BatchPredictResult>>(
      `/predict/${encodeURIComponent(modelName)}/batch`,
      fd,
      {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 120_000, // Batch can take time
      },
    )
    if (!r.data.data) throw new Error('배치 예측에 실패했습니다.')
    return r.data.data
  } catch (error) {
    const detail = extractDetail(error)
    if (detail) throw new Error(detail)
    throw error
  }
}

// ── GET /predict/outputs/{filename} — download saved prediction CSV ───────────

/**
 * Extract filename from an absolute output_path returned by the batch API.
 * e.g. "/app/outputs/predictions/sales_drop_predictor_v1_20260605_124512.csv" → "sales_drop_predictor_v1_20260605_124512.csv"
 */
export function extractFilenameFromPath(outputPath: string): string {
  return outputPath.split('/').pop() ?? outputPath
}

/**
 * Trigger a browser download for a saved prediction CSV.
 * Uses fetch to handle auth headers properly, then creates a temporary blob link.
 */
export async function downloadPredictionCsv(outputPath: string): Promise<void> {
  const filename = extractFilenameFromPath(outputPath)
  const url = `${getApiBaseUrl()}/predict/outputs/${encodeURIComponent(filename)}`

  const headers: Record<string, string> = {}
  const apiKey = getApiKey()
  if (apiKey) headers['X-API-Key'] = apiKey

  const res = await fetch(url, { headers })
  if (!res.ok) {
    throw new Error(
      res.status === 404
        ? '파일을 찾을 수 없습니다. 서버에서 삭제되었을 수 있습니다.'
        : `다운로드 실패 (${res.status})`,
    )
  }

  const blob = await res.blob()
  const blobUrl = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = blobUrl
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(blobUrl)
}
