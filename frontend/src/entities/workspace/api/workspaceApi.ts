import apiClient, { type ApiResponse } from '@/shared/api/client'
import type { WorkspaceCreate, WorkspaceResponse, WorkspaceUpdate } from '../model/types'

export async function getWorkspaces(): Promise<WorkspaceResponse[]> {
  const r = await apiClient.get<ApiResponse<WorkspaceResponse[]>>('/workspaces')
  return r.data.data ?? []
}

export async function getWorkspace(workspaceId: string): Promise<WorkspaceResponse> {
  const r = await apiClient.get<ApiResponse<WorkspaceResponse>>(
    `/workspaces/${encodeURIComponent(workspaceId)}`,
  )
  if (!r.data.data) throw new Error('워크스페이스를 찾을 수 없습니다.')
  return r.data.data
}

export async function createWorkspace(payload: WorkspaceCreate): Promise<WorkspaceResponse> {
  const r = await apiClient.post<ApiResponse<WorkspaceResponse>>('/workspaces', payload)
  if (!r.data.data) throw new Error('워크스페이스 생성에 실패했습니다.')
  return r.data.data
}

export async function updateWorkspace(
  workspaceId: string,
  payload: WorkspaceUpdate,
): Promise<WorkspaceResponse> {
  const r = await apiClient.put<ApiResponse<WorkspaceResponse>>(
    `/workspaces/${encodeURIComponent(workspaceId)}`,
    payload,
  )
  if (!r.data.data) throw new Error('워크스페이스 수정에 실패했습니다.')
  return r.data.data
}

export async function deleteWorkspace(workspaceId: string): Promise<void> {
  await apiClient.delete(`/workspaces/${encodeURIComponent(workspaceId)}`)
}
