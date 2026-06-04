import apiClient, { type ApiResponse } from './client'

export interface HealthData {
  status: string
  app_name: string
  version: string
  environment: string
}

export async function getHealth(): Promise<HealthData> {
  const response = await apiClient.get<ApiResponse<HealthData>>('/health')
  const data = response.data.data
  if (!data) {
    throw new Error('서버 상태 정보를 가져올 수 없습니다.')
  }
  return data
}
