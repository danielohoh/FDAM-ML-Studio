import apiClient, { type ApiResponse } from '@/shared/api/client'
import type { ModelDetail, ModelSummary, ModelVersion } from '../model/types'

// ── GET /models ───────────────────────────────────────────────────────────────
export async function getModels(): Promise<ModelSummary[]> {
  const r = await apiClient.get<ApiResponse<ModelSummary[]>>('/models')
  if (!r.data.data) throw new Error('모델 목록을 가져올 수 없습니다.')
  return r.data.data
}

// ── GET /models/{model_name} ──────────────────────────────────────────────────
export async function getModelVersions(modelName: string): Promise<ModelVersion[]> {
  const r = await apiClient.get<ApiResponse<ModelVersion[]>>(
    `/models/${encodeURIComponent(modelName)}`,
  )
  if (!r.data.data) throw new Error('모델 버전 목록을 가져올 수 없습니다.')
  return r.data.data
}

// ── GET /models/{model_name}/{version} ────────────────────────────────────────
export async function getModelDetail(
  modelName: string,
  version: string,
): Promise<ModelDetail> {
  const r = await apiClient.get<ApiResponse<ModelDetail>>(
    `/models/${encodeURIComponent(modelName)}/${encodeURIComponent(version)}`,
  )
  if (!r.data.data) throw new Error('모델 정보를 가져올 수 없습니다.')
  return r.data.data
}

// ── POST /models/{model_name}/{version}/promote ───────────────────────────────
export async function promoteModel(
  modelName: string,
  version: string,
): Promise<ModelDetail> {
  const r = await apiClient.post<ApiResponse<ModelDetail>>(
    `/models/${encodeURIComponent(modelName)}/${encodeURIComponent(version)}/promote`,
  )
  if (!r.data.data) throw new Error('모델 승격에 실패했습니다.')
  return r.data.data
}

// ── POST /models/{model_name}/{version}/archive ───────────────────────────────
// Returns 400 if status === 'production' — we surface that message to the UI
export async function archiveModel(
  modelName: string,
  version: string,
): Promise<ModelDetail> {
  try {
    const r = await apiClient.post<ApiResponse<ModelDetail>>(
      `/models/${encodeURIComponent(modelName)}/${encodeURIComponent(version)}/archive`,
    )
    if (!r.data.data) throw new Error('모델 아카이브에 실패했습니다.')
    return r.data.data
  } catch (error) {
    // Surface the 400 "cannot archive production" detail as a clean Error
    const detail = (error as { response?: { data?: { detail?: string } } })
      ?.response?.data?.detail
    if (detail && typeof detail === 'string') {
      throw new Error(detail)
    }
    throw error
  }
}
