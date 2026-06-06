import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createModelType, getModelTypes, updateModelType } from '@/entities/modelType/api/modelTypeApi'
import type { ModelTypeCreate, ModelTypeUpdate } from '@/entities/modelType/model/types'

export const MODEL_TYPES_KEY = ['model-types'] as const

export function useModelTypes() {
  return useQuery({
    queryKey: MODEL_TYPES_KEY,
    queryFn: getModelTypes,
  })
}

export function useCreateModelType() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: ModelTypeCreate) => createModelType(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: MODEL_TYPES_KEY })
    },
  })
}

export function useUpdateModelType() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ code, payload }: { code: string; payload: ModelTypeUpdate }) =>
      updateModelType(code, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: MODEL_TYPES_KEY })
    },
  })
}
