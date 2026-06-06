import apiClient, { type ApiResponse } from '@/shared/api/client'
import type {
  AutoMapRequest,
  AutoMapResponse,
  FeatureColumnMappingCreate,
  FeatureColumnMappingResponse,
  FeatureColumnMappingUpdate,
  FeatureTemplateCreate,
  FeatureTemplateFilters,
  FeatureTemplateItemCreate,
  FeatureTemplateItemResponse,
  FeatureTemplateItemUpdate,
  FeatureTemplateResponse,
  FeatureTemplateUpdate,
} from '../model/types'

// ─── Feature Template CRUD ─────────────────────────────────────────────────────

export async function getFeatureTemplates(
  filters?: FeatureTemplateFilters,
): Promise<FeatureTemplateResponse[]> {
  const params = new URLSearchParams()
  if (filters?.model_type_code) params.set('model_type_code', filters.model_type_code)
  if (filters?.scope_type) params.set('scope_type', filters.scope_type)
  if (filters?.company_id) params.set('company_id', filters.company_id)
  if (filters?.brand_id) params.set('brand_id', filters.brand_id)
  const qs = params.toString()
  const r = await apiClient.get<ApiResponse<FeatureTemplateResponse[]>>(
    `/feature-templates${qs ? `?${qs}` : ''}`,
  )
  return r.data.data ?? []
}

export async function getFeatureTemplate(
  templateId: string,
): Promise<FeatureTemplateResponse> {
  const r = await apiClient.get<ApiResponse<FeatureTemplateResponse>>(
    `/feature-templates/${encodeURIComponent(templateId)}`,
  )
  if (!r.data.data) throw new Error('변수 템플릿을 찾을 수 없습니다.')
  return r.data.data
}

export async function createFeatureTemplate(
  payload: FeatureTemplateCreate,
): Promise<FeatureTemplateResponse> {
  const r = await apiClient.post<ApiResponse<FeatureTemplateResponse>>(
    '/feature-templates',
    payload,
  )
  if (!r.data.data) throw new Error('변수 템플릿 생성에 실패했습니다.')
  return r.data.data
}

export async function updateFeatureTemplate(
  templateId: string,
  payload: FeatureTemplateUpdate,
): Promise<FeatureTemplateResponse> {
  const r = await apiClient.put<ApiResponse<FeatureTemplateResponse>>(
    `/feature-templates/${encodeURIComponent(templateId)}`,
    payload,
  )
  if (!r.data.data) throw new Error('변수 템플릿 수정에 실패했습니다.')
  return r.data.data
}

export async function deleteFeatureTemplate(templateId: string): Promise<void> {
  await apiClient.delete(`/feature-templates/${encodeURIComponent(templateId)}`)
}

// ─── Feature Template Items ────────────────────────────────────────────────────

export async function getFeatureTemplateItems(
  templateId: string,
): Promise<FeatureTemplateItemResponse[]> {
  const r = await apiClient.get<ApiResponse<FeatureTemplateItemResponse[]>>(
    `/feature-templates/${encodeURIComponent(templateId)}/items`,
  )
  return r.data.data ?? []
}

export async function createFeatureTemplateItem(
  templateId: string,
  payload: FeatureTemplateItemCreate,
): Promise<FeatureTemplateItemResponse> {
  const r = await apiClient.post<ApiResponse<FeatureTemplateItemResponse>>(
    `/feature-templates/${encodeURIComponent(templateId)}/items`,
    payload,
  )
  if (!r.data.data) throw new Error('변수 항목 생성에 실패했습니다.')
  return r.data.data
}

export async function updateFeatureTemplateItem(
  templateId: string,
  itemId: number,
  payload: FeatureTemplateItemUpdate,
): Promise<FeatureTemplateItemResponse> {
  const r = await apiClient.put<ApiResponse<FeatureTemplateItemResponse>>(
    `/feature-templates/${encodeURIComponent(templateId)}/items/${itemId}`,
    payload,
  )
  if (!r.data.data) throw new Error('변수 항목 수정에 실패했습니다.')
  return r.data.data
}

export async function deleteFeatureTemplateItem(
  templateId: string,
  itemId: number,
): Promise<void> {
  await apiClient.delete(
    `/feature-templates/${encodeURIComponent(templateId)}/items/${itemId}`,
  )
}

// ─── Column Mappings ───────────────────────────────────────────────────────────

export async function getFeatureTemplateMappings(
  templateId: string,
  datasetId?: string,
): Promise<FeatureColumnMappingResponse[]> {
  const qs = datasetId ? `?dataset_id=${encodeURIComponent(datasetId)}` : ''
  const r = await apiClient.get<ApiResponse<FeatureColumnMappingResponse[]>>(
    `/feature-templates/${encodeURIComponent(templateId)}/mappings${qs}`,
  )
  return r.data.data ?? []
}

export async function createFeatureTemplateMapping(
  templateId: string,
  payload: FeatureColumnMappingCreate,
): Promise<FeatureColumnMappingResponse> {
  const r = await apiClient.post<ApiResponse<FeatureColumnMappingResponse>>(
    `/feature-templates/${encodeURIComponent(templateId)}/mappings`,
    payload,
  )
  if (!r.data.data) throw new Error('컬럼 매핑 생성에 실패했습니다.')
  return r.data.data
}

export async function updateFeatureTemplateMapping(
  templateId: string,
  mappingId: number,
  payload: FeatureColumnMappingUpdate,
): Promise<FeatureColumnMappingResponse> {
  const r = await apiClient.put<ApiResponse<FeatureColumnMappingResponse>>(
    `/feature-templates/${encodeURIComponent(templateId)}/mappings/${mappingId}`,
    payload,
  )
  if (!r.data.data) throw new Error('컬럼 매핑 수정에 실패했습니다.')
  return r.data.data
}

export async function deleteFeatureTemplateMapping(
  templateId: string,
  mappingId: number,
): Promise<void> {
  await apiClient.delete(
    `/feature-templates/${encodeURIComponent(templateId)}/mappings/${mappingId}`,
  )
}

// ─── Auto Map ──────────────────────────────────────────────────────────────────

export async function autoMapFeatureTemplate(
  templateId: string,
  payload: AutoMapRequest,
): Promise<AutoMapResponse> {
  const r = await apiClient.post<ApiResponse<AutoMapResponse>>(
    `/feature-templates/${encodeURIComponent(templateId)}/auto-map`,
    payload,
  )
  if (!r.data.data) throw new Error('자동 매핑 실행에 실패했습니다.')
  return r.data.data
}
