// Brand domain types — mirrors Phase 6-C backend response schemas.

export interface BrandResponse {
  brand_id: string
  company_id: string | null
  workspace_id: string | null
  brand_name: string
  industry_type: string | null
  created_at: string
}

export interface BrandCreate {
  brand_id: string
  brand_name: string
  industry_type?: string
  workspace_id?: string
}

export interface BrandUpdate {
  brand_name?: string
  industry_type?: string
  workspace_id?: string
}
