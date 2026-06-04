import apiClient, { type ApiResponse } from '@/shared/api/client'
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
