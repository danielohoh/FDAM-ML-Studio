// Company domain types — mirrors Phase 6-C backend response schemas.

export interface CompanyResponse {
  company_id: string
  company_name: string
  workspace_id: string | null
  business_type: string | null
  created_at: string
}

export interface CompanyCreate {
  company_id: string
  company_name: string
  workspace_id?: string
  business_type?: string
}

export interface CompanyUpdate {
  company_name?: string
  workspace_id?: string
  business_type?: string
}
