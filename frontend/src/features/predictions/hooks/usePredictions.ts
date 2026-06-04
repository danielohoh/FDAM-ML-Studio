import { useMutation } from '@tanstack/react-query'
import { predictBatch, predictSingle } from '@/entities/prediction/api/predictionApi'
import type { BatchPredictPayload, PredictRequest } from '@/entities/prediction/model/types'

// ── Single-record prediction mutation ────────────────────────────────────────
// Predictions don't affect model state, so no query invalidation needed.
export function usePredictSingle() {
  return useMutation({
    mutationFn: ({
      modelName,
      payload,
    }: {
      modelName: string
      payload: PredictRequest
    }) => predictSingle(modelName, payload),
  })
}

// ── Batch CSV prediction mutation ─────────────────────────────────────────────
export function usePredictBatch() {
  return useMutation({
    mutationFn: ({
      modelName,
      payload,
    }: {
      modelName: string
      payload: BatchPredictPayload
    }) => predictBatch(modelName, payload),
  })
}
