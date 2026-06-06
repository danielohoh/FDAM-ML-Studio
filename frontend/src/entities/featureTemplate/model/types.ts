// Feature Template domain types — mirrors Phase 6-D backend Pydantic schemas exactly.

// ─── Feature Template ──────────────────────────────────────────────────────────

export interface FeatureTemplateResponse {
  template_id: string
  template_name: string
  model_type_code: string | null
  task: string
  target_column: string | null
  scope_type: string
  workspace_id: string | null
  company_id: string | null
  brand_id: string | null
  description: string | null
  created_at: string
}

export interface FeatureTemplateCreate {
  template_id: string
  template_name: string
  model_type_code?: string
  task: string
  target_column?: string
  scope_type?: string
  workspace_id?: string
  company_id?: string
  brand_id?: string
  description?: string
}

export interface FeatureTemplateUpdate {
  template_name?: string
  model_type_code?: string
  task?: string
  target_column?: string
  scope_type?: string
  workspace_id?: string
  company_id?: string
  brand_id?: string
  description?: string
}

export interface FeatureTemplateFilters {
  model_type_code?: string
  scope_type?: string
  company_id?: string
  brand_id?: string
}

// ─── Feature Template Item ─────────────────────────────────────────────────────

export interface FeatureTemplateItemResponse {
  id: number
  template_id: string
  feature_name: string
  feature_group: string | null
  feature_type: string | null
  required_yn: boolean
  default_value: string | null
  description: string | null
  sort_order: number
  created_at: string
}

export interface FeatureTemplateItemCreate {
  feature_name: string
  feature_group?: string
  feature_type?: string
  required_yn?: boolean
  default_value?: string
  description?: string
  sort_order?: number
}

export interface FeatureTemplateItemUpdate {
  feature_name?: string
  feature_group?: string
  feature_type?: string
  required_yn?: boolean
  default_value?: string
  description?: string
  sort_order?: number
}

// ─── Column Mapping ────────────────────────────────────────────────────────────

export interface FeatureColumnMappingResponse {
  id: number
  template_id: string
  standard_feature_name: string
  source_column_name: string
  dataset_id: string | null
  transform_rule: Record<string, unknown> | null
  created_at: string
}

export interface FeatureColumnMappingCreate {
  standard_feature_name: string
  source_column_name: string
  dataset_id?: string
  transform_rule?: Record<string, unknown>
}

export interface FeatureColumnMappingUpdate {
  source_column_name?: string
  dataset_id?: string
  transform_rule?: Record<string, unknown>
}

// ─── Auto Map ──────────────────────────────────────────────────────────────────

export interface AutoMapRequest {
  dataset_columns: string[]
  dataset_id?: string
  overwrite?: boolean
}

export interface AutoMapResult {
  standard_feature_name: string
  source_column_name: string
  match_method: 'exact' | 'lowercase' | 'snake_case'
}

export interface AutoMapResponse {
  template_id: string
  dataset_id: string | null
  mapped: AutoMapResult[]
  unmapped_required: string[]
  unmapped_optional: string[]
  warnings: string[]
  mappings_created: number
}
