import apiClient, { type ApiResponse } from '@/shared/api/client'
import type { BrandCreate, BrandResponse, BrandUpdate } from '../model/types'

export async function getBrandsByCompany(companyId: string): Promise<BrandResponse[]> {
  const r = await apiClient.get<ApiResponse<BrandResponse[]>>(
    `/companies/${encodeURIComponent(companyId)}/brands`,
  )
  return r.data.data ?? []
}

export async function getBrand(brandId: string): Promise<BrandResponse> {
  const r = await apiClient.get<ApiResponse<BrandResponse>>(
    `/brands/${encodeURIComponent(brandId)}`,
  )
  if (!r.data.data) throw new Error('브랜드를 찾을 수 없습니다.')
  return r.data.data
}

export async function createBrand(
  companyId: string,
  payload: BrandCreate,
): Promise<BrandResponse> {
  const r = await apiClient.post<ApiResponse<BrandResponse>>(
    `/companies/${encodeURIComponent(companyId)}/brands`,
    payload,
  )
  if (!r.data.data) throw new Error('브랜드 생성에 실패했습니다.')
  return r.data.data
}

export async function updateBrand(
  brandId: string,
  payload: BrandUpdate,
): Promise<BrandResponse> {
  const r = await apiClient.put<ApiResponse<BrandResponse>>(
    `/brands/${encodeURIComponent(brandId)}`,
    payload,
  )
  if (!r.data.data) throw new Error('브랜드 수정에 실패했습니다.')
  return r.data.data
}
