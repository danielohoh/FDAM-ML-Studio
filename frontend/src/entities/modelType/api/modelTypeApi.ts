import apiClient, { type ApiResponse } from '@/shared/api/client'
import type { ModelTypeCreate, ModelTypeResponse, ModelTypeUpdate } from '../model/types'

export async function getModelTypes(): Promise<ModelTypeResponse[]> {
  const r = await apiClient.get<ApiResponse<ModelTypeResponse[]>>('/model-types')
  return r.data.data ?? []
}

export async function getModelType(code: string): Promise<ModelTypeResponse> {
  const r = await apiClient.get<ApiResponse<ModelTypeResponse>>(
    `/model-types/${encodeURIComponent(code)}`,
  )
  if (!r.data.data) throw new Error('모델 타입을 찾을 수 없습니다.')
  return r.data.data
}

export async function createModelType(payload: ModelTypeCreate): Promise<ModelTypeResponse> {
  const r = await apiClient.post<ApiResponse<ModelTypeResponse>>('/model-types', payload)
  if (!r.data.data) throw new Error('모델 타입 생성에 실패했습니다.')
  return r.data.data
}

export async function updateModelType(
  code: string,
  payload: ModelTypeUpdate,
): Promise<ModelTypeResponse> {
  const r = await apiClient.put<ApiResponse<ModelTypeResponse>>(
    `/model-types/${encodeURIComponent(code)}`,
    payload,
  )
  if (!r.data.data) throw new Error('모델 타입 수정에 실패했습니다.')
  return r.data.data
}
