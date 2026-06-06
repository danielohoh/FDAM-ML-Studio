import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  autoMapFeatureTemplate,
  createFeatureTemplate,
  createFeatureTemplateItem,
  createFeatureTemplateMapping,
  deleteFeatureTemplate,
  deleteFeatureTemplateItem,
  deleteFeatureTemplateMapping,
  getFeatureTemplate,
  getFeatureTemplateItems,
  getFeatureTemplateMappings,
  getFeatureTemplates,
  updateFeatureTemplate,
  updateFeatureTemplateItem,
  updateFeatureTemplateMapping,
} from '@/entities/featureTemplate/api/featureTemplateApi'
import type {
  AutoMapRequest,
  FeatureColumnMappingCreate,
  FeatureColumnMappingUpdate,
  FeatureTemplateCreate,
  FeatureTemplateFilters,
  FeatureTemplateItemCreate,
  FeatureTemplateItemUpdate,
  FeatureTemplateUpdate,
} from '@/entities/featureTemplate/model/types'

// ─── Query Keys ───────────────────────────────────────────────────────────────

export const FEATURE_TEMPLATES_KEY = ['feature-templates'] as const

export function itemsKey(templateId: string) {
  return ['feature-template-items', templateId] as const
}

export function mappingsKey(templateId: string, datasetId?: string) {
  return ['feature-template-mappings', templateId, datasetId ?? 'all'] as const
}

// ─── Feature Template Queries ──────────────────────────────────────────────────

export function useFeatureTemplates(filters?: FeatureTemplateFilters) {
  return useQuery({
    queryKey: [...FEATURE_TEMPLATES_KEY, filters ?? {}],
    queryFn: () => getFeatureTemplates(filters),
  })
}

export function useFeatureTemplate(templateId: string | null) {
  return useQuery({
    queryKey: [...FEATURE_TEMPLATES_KEY, templateId],
    queryFn: () => getFeatureTemplate(templateId!),
    enabled: !!templateId,
  })
}

// ─── Feature Template Mutations ────────────────────────────────────────────────

export function useCreateFeatureTemplate() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: FeatureTemplateCreate) => createFeatureTemplate(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: FEATURE_TEMPLATES_KEY })
    },
  })
}

export function useUpdateFeatureTemplate() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: FeatureTemplateUpdate }) =>
      updateFeatureTemplate(id, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: FEATURE_TEMPLATES_KEY })
    },
  })
}

export function useDeleteFeatureTemplate() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => deleteFeatureTemplate(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: FEATURE_TEMPLATES_KEY })
    },
  })
}

// ─── Feature Item Queries ──────────────────────────────────────────────────────

export function useFeatureItems(templateId: string | null) {
  return useQuery({
    queryKey: templateId ? itemsKey(templateId) : ['feature-template-items-disabled'],
    queryFn: () => getFeatureTemplateItems(templateId!),
    enabled: !!templateId,
  })
}

// ─── Feature Item Mutations ────────────────────────────────────────────────────

export function useCreateFeatureItem(templateId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: FeatureTemplateItemCreate) =>
      createFeatureTemplateItem(templateId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: itemsKey(templateId) })
    },
  })
}

export function useUpdateFeatureItem(templateId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ itemId, payload }: { itemId: number; payload: FeatureTemplateItemUpdate }) =>
      updateFeatureTemplateItem(templateId, itemId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: itemsKey(templateId) })
    },
  })
}

export function useDeleteFeatureItem(templateId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (itemId: number) => deleteFeatureTemplateItem(templateId, itemId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: itemsKey(templateId) })
    },
  })
}

// ─── Column Mapping Queries ────────────────────────────────────────────────────

export function useColumnMappings(templateId: string | null, datasetId?: string) {
  return useQuery({
    queryKey: templateId
      ? mappingsKey(templateId, datasetId)
      : ['feature-template-mappings-disabled'],
    queryFn: () => getFeatureTemplateMappings(templateId!, datasetId),
    enabled: !!templateId,
  })
}

// ─── Column Mapping Mutations ──────────────────────────────────────────────────

export function useCreateColumnMapping(templateId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: FeatureColumnMappingCreate) =>
      createFeatureTemplateMapping(templateId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: mappingsKey(templateId) })
    },
  })
}

export function useUpdateColumnMapping(templateId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      mappingId,
      payload,
    }: {
      mappingId: number
      payload: FeatureColumnMappingUpdate
    }) => updateFeatureTemplateMapping(templateId, mappingId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: mappingsKey(templateId) })
    },
  })
}

export function useDeleteColumnMapping(templateId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (mappingId: number) => deleteFeatureTemplateMapping(templateId, mappingId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: mappingsKey(templateId) })
    },
  })
}

// ─── Auto Map Mutation ─────────────────────────────────────────────────────────

export function useAutoMapColumns(templateId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: AutoMapRequest) => autoMapFeatureTemplate(templateId, payload),
    onSuccess: () => {
      // Invalidate both mappings and items (auto-map creates mappings, items stay but context updates)
      void queryClient.invalidateQueries({ queryKey: mappingsKey(templateId) })
      void queryClient.invalidateQueries({ queryKey: itemsKey(templateId) })
    },
  })
}
