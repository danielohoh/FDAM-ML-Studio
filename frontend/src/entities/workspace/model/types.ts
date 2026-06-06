// Workspace domain types — mirrors Phase 6-C backend response schemas.

export interface WorkspaceResponse {
  workspace_id: string
  workspace_name: string
  description: string | null
  created_at: string
}

export interface WorkspaceCreate {
  workspace_id: string
  workspace_name: string
  description?: string
}

export interface WorkspaceUpdate {
  workspace_name?: string
  description?: string
}
