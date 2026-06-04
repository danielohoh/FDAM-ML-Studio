import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  archiveModel,
  getModelDetail,
  getModelVersions,
  getModels,
  promoteModel,
} from '@/entities/model/api/modelApi'

// ── Query key factory ─────────────────────────────────────────────────────────
export const MODELS_KEY = ['models'] as const
export const modelVersionsKey = (modelName: string) =>
  ['models', modelName] as const
export const modelDetailKey = (modelName: string, version: string) =>
  ['models', modelName, version] as const

// ── List all models (grouped summaries) ───────────────────────────────────────
export function useModels() {
  return useQuery({
    queryKey: MODELS_KEY,
    queryFn: getModels,
  })
}

// ── All versions of one model ─────────────────────────────────────────────────
export function useModelVersions(modelName: string | null) {
  return useQuery({
    queryKey: modelVersionsKey(modelName ?? ''),
    queryFn: () => getModelVersions(modelName!),
    enabled: !!modelName,
  })
}

// ── Full detail of one version ────────────────────────────────────────────────
export function useModelDetail(
  modelName: string | null,
  version: string | null,
) {
  return useQuery({
    queryKey: modelDetailKey(modelName ?? '', version ?? ''),
    queryFn: () => getModelDetail(modelName!, version!),
    enabled: !!modelName && !!version,
  })
}

// ── Promote mutation ──────────────────────────────────────────────────────────
export function usePromoteModel() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      modelName,
      version,
    }: {
      modelName: string
      version: string
    }) => promoteModel(modelName, version),
    onSuccess: (_, { modelName, version }) => {
      // Refresh model list (production_version changes), version list, and detail
      void queryClient.invalidateQueries({ queryKey: MODELS_KEY })
      void queryClient.invalidateQueries({
        queryKey: modelVersionsKey(modelName),
      })
      void queryClient.invalidateQueries({
        queryKey: modelDetailKey(modelName, version),
      })
    },
  })
}

// ── Archive mutation ──────────────────────────────────────────────────────────
export function useArchiveModel() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      modelName,
      version,
    }: {
      modelName: string
      version: string
    }) => archiveModel(modelName, version),
    onSuccess: (_, { modelName, version }) => {
      void queryClient.invalidateQueries({ queryKey: MODELS_KEY })
      void queryClient.invalidateQueries({
        queryKey: modelVersionsKey(modelName),
      })
      void queryClient.invalidateQueries({
        queryKey: modelDetailKey(modelName, version),
      })
    },
  })
}
