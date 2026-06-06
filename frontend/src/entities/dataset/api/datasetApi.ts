import apiClient, { type ApiResponse } from '@/shared/api/client'
import type {
  DatasetDetail,
  DatasetListItem,
  DatasetPreview,
  UploadPayload,
} from '../model/types'

export async function getDatasets(): Promise<DatasetListItem[]> {
  const r = await apiClient.get<ApiResponse<DatasetListItem[]>>('/datasets')
  if (!r.data.data) throw new Error('데이터셋 목록을 가져올 수 없습니다.')
  return r.data.data
}

export async function getDataset(id: string): Promise<DatasetDetail> {
  const r = await apiClient.get<ApiResponse<DatasetDetail>>(`/datasets/${id}`)
  if (!r.data.data) throw new Error('데이터셋 정보를 가져올 수 없습니다.')
  return r.data.data
}

export async function getDatasetPreview(
  id: string,
  limit: number,
): Promise<DatasetPreview> {
  const r = await apiClient.get<ApiResponse<DatasetPreview>>(
    `/datasets/${id}/preview`,
    { params: { limit } },
  )
  if (!r.data.data) throw new Error('미리보기 데이터를 가져올 수 없습니다.')
  return r.data.data
}

export async function uploadDataset(payload: UploadPayload): Promise<DatasetDetail> {
  const fd = new FormData()
  fd.append('file', payload.file)
  fd.append('dataset_name', payload.dataset_name)
  fd.append('task', payload.task)
  if (payload.target) fd.append('target', payload.target)
  // Phase 6-G: optional workspace context fields
  if (payload.workspace_id) fd.append('workspace_id', payload.workspace_id)
  if (payload.company_id) fd.append('company_id', payload.company_id)
  if (payload.brand_id) fd.append('brand_id', payload.brand_id)
  if (payload.dataset_type) fd.append('dataset_type', payload.dataset_type)
  if (payload.model_type_code) fd.append('model_type_code', payload.model_type_code)
  if (payload.template_id) fd.append('template_id', payload.template_id)

  const r = await apiClient.post<ApiResponse<DatasetDetail>>(
    '/datasets/upload',
    fd,
    {
      headers: { 'Content-Type': 'multipart/form-data' },
    },
  )
  if (!r.data.data) throw new Error('업로드에 실패했습니다.')
  return r.data.data
}
