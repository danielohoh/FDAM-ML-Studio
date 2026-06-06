import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createCompany, getCompanies, updateCompany } from '@/entities/company/api/companyApi'
import type { CompanyCreate, CompanyUpdate } from '@/entities/company/model/types'

export const COMPANIES_KEY = ['companies'] as const

export function useCompanies(workspaceId?: string) {
  return useQuery({
    queryKey: [...COMPANIES_KEY, workspaceId ?? 'all'],
    queryFn: () => getCompanies(workspaceId),
  })
}

export function useCreateCompany() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: CompanyCreate) => createCompany(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: COMPANIES_KEY })
    },
  })
}

export function useUpdateCompany() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: CompanyUpdate }) =>
      updateCompany(id, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: COMPANIES_KEY })
    },
  })
}
