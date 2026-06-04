import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  getDataset,
  getDatasetPreview,
  getDatasets,
  uploadDataset,
} from '@/entities/dataset/api/datasetApi'
import type { UploadPayload } from '@/entities/dataset/model/types'

// ── Query key factory ─────────────────────────────────────────────────────
export const DATASETS_KEY = ['datasets'] as const
const datasetKey = (id: string) => ['datasets', id] as const
const previewKey = (id: string, limit: number) =>
  ['datasets', id, 'preview', limit] as const

// ── List ──────────────────────────────────────────────────────────────────
export function useDatasets() {
  return useQuery({
    queryKey: DATASETS_KEY,
    queryFn: getDatasets,
  })
}

// ── Detail ────────────────────────────────────────────────────────────────
export function useDataset(id: string | null) {
  return useQuery({
    queryKey: datasetKey(id ?? ''),
    queryFn: () => getDataset(id!),
    enabled: !!id,
  })
}

// ── Preview ───────────────────────────────────────────────────────────────
export function useDatasetPreview(id: string | null, limit: number) {
  return useQuery({
    queryKey: previewKey(id ?? '', limit),
    queryFn: () => getDatasetPreview(id!, limit),
    enabled: !!id,
  })
}

// ── Upload mutation ───────────────────────────────────────────────────────
export function useUploadDataset() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: UploadPayload) => uploadDataset(payload),
    onSuccess: () => {
      // Refresh the datasets list after a successful upload
      void queryClient.invalidateQueries({ queryKey: DATASETS_KEY })
    },
  })
}
