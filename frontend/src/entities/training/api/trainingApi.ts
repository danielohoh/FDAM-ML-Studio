import apiClient, { type ApiResponse } from '@/shared/api/client'
import type {
  TrainingJobDetail,
  TrainingJobListItem,
  TrainingJobRequest,
} from '../model/types'

export async function getTrainingJobs(): Promise<TrainingJobListItem[]> {
  const r = await apiClient.get<ApiResponse<TrainingJobListItem[]>>('/training/jobs')
  if (!r.data.data) throw new Error('학습 Job 목록을 가져올 수 없습니다.')
  return r.data.data
}

export async function getTrainingJob(id: string): Promise<TrainingJobDetail> {
  const r = await apiClient.get<ApiResponse<TrainingJobDetail>>(
    `/training/jobs/${id}`,
  )
  if (!r.data.data) throw new Error('학습 Job 정보를 가져올 수 없습니다.')
  return r.data.data
}

export async function createTrainingJob(
  payload: TrainingJobRequest,
): Promise<TrainingJobDetail> {
  const r = await apiClient.post<ApiResponse<TrainingJobDetail>>(
    '/training/jobs',
    payload,
    { timeout: 300_000 }, // 5 min — training pipeline runs synchronously
  )
  if (!r.data.data) throw new Error('학습 Job 생성에 실패했습니다.')
  return r.data.data
}
