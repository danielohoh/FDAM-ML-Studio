import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createBrand, getBrandsByCompany, updateBrand } from '@/entities/brand/api/brandApi'
import type { BrandCreate, BrandUpdate } from '@/entities/brand/model/types'

export const brandsKey = (companyId: string) => ['brands', companyId] as const

export function useBrandsByCompany(companyId: string | null) {
  return useQuery({
    queryKey: brandsKey(companyId ?? ''),
    queryFn: () => getBrandsByCompany(companyId!),
    enabled: !!companyId,
  })
}

export function useCreateBrand() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ companyId, payload }: { companyId: string; payload: BrandCreate }) =>
      createBrand(companyId, payload),
    onSuccess: (_, { companyId }) => {
      void queryClient.invalidateQueries({ queryKey: brandsKey(companyId) })
    },
  })
}

export function useUpdateBrand() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ brandId, payload }: { brandId: string; payload: BrandUpdate }) =>
      updateBrand(brandId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['brands'] })
    },
  })
}
