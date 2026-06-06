import apiClient, { type ApiResponse } from '@/shared/api/client'
import type { CompanyCreate, CompanyResponse, CompanyUpdate } from '../model/types'

export async function getCompanies(workspaceId?: string): Promise<CompanyResponse[]> {
  const params = workspaceId ? `?workspace_id=${encodeURIComponent(workspaceId)}` : ''
  const r = await apiClient.get<ApiResponse<CompanyResponse[]>>(`/companies${params}`)
  return r.data.data ?? []
}

export async function getCompany(companyId: string): Promise<CompanyResponse> {
  const r = await apiClient.get<ApiResponse<CompanyResponse>>(
    `/companies/${encodeURIComponent(companyId)}`,
  )
  if (!r.data.data) throw new Error('고객사를 찾을 수 없습니다.')
  return r.data.data
}

export async function createCompany(payload: CompanyCreate): Promise<CompanyResponse> {
  const r = await apiClient.post<ApiResponse<CompanyResponse>>('/companies', payload)
  if (!r.data.data) throw new Error('고객사 생성에 실패했습니다.')
  return r.data.data
}

export async function updateCompany(
  companyId: string,
  payload: CompanyUpdate,
): Promise<CompanyResponse> {
  const r = await apiClient.put<ApiResponse<CompanyResponse>>(
    `/companies/${encodeURIComponent(companyId)}`,
    payload,
  )
  if (!r.data.data) throw new Error('고객사 수정에 실패했습니다.')
  return r.data.data
}
