import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createTrainingJob,
  getTrainingJob,
  getTrainingJobs,
} from '@/entities/training/api/trainingApi'
import type { TrainingJobRequest } from '@/entities/training/model/types'

// ── Query key factory ─────────────────────────────────────────────────────────
export const TRAINING_JOBS_KEY = ['training-jobs'] as const
const trainingJobKey = (id: string) => ['training-jobs', id] as const

// ── List ──────────────────────────────────────────────────────────────────────
export function useTrainingJobs() {
  return useQuery({
    queryKey: TRAINING_JOBS_KEY,
    queryFn: getTrainingJobs,
  })
}

// ── Detail ────────────────────────────────────────────────────────────────────
export function useTrainingJob(id: string | null) {
  return useQuery({
    queryKey: trainingJobKey(id ?? ''),
    queryFn: () => getTrainingJob(id!),
    enabled: !!id,
  })
}

// ── Create mutation ───────────────────────────────────────────────────────────
export function useCreateTrainingJob() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: TrainingJobRequest) => createTrainingJob(payload),
    onSuccess: () => {
      // Refresh the jobs list after a successful (or failed) run
      void queryClient.invalidateQueries({ queryKey: TRAINING_JOBS_KEY })
    },
  })
}
