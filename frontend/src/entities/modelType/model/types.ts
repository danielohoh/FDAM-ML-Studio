// ModelType domain types — mirrors Phase 6-C backend response schemas.

export interface ModelTypeResponse {
  model_type_code: string
  model_type_name: string
  description: string | null
  created_at: string
}

export interface ModelTypeCreate {
  model_type_code: string
  model_type_name: string
  description?: string
}

export interface ModelTypeUpdate {
  model_type_name?: string
  description?: string
}
