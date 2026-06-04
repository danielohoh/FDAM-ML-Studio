import { useTrainingJobs } from '../hooks/useTraining'
import {
  STATUS_LABEL,
  STATUS_VARIANT,
  TASK_BADGE_LABEL,
  type JobStatus,
  type TrainingTask,
} from '@/entities/training/model/types'
import { StatusBadge } from '@/shared/ui/Badge/StatusBadge'
import { EmptyState, ErrorState, Spinner } from '@/shared/ui/States'
import styles from './TrainingJobList.module.css'

interface TrainingJobListProps {
  onSelectJob: (jobId: string) => void
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString('ko-KR', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function TaskBadge({ task }: { task: TrainingTask }) {
  const colorMap: Record<TrainingTask, string> = {
    classification: styles.taskClassification,
    regression: styles.taskRegression,
    anomaly: styles.taskAnomaly,
  }
  return (
    <span className={`${styles.taskBadge} ${colorMap[task] ?? ''}`}>
      {TASK_BADGE_LABEL[task] ?? task}
    </span>
  )
}

export function TrainingJobList({ onSelectJob }: TrainingJobListProps) {
  const { data: jobs, isLoading, isError, error, refetch } = useTrainingJobs()

  if (isLoading) {
    return (
      <div className={styles.loadingCenter}>
        <Spinner />
      </div>
    )
  }

  if (isError) {
    return (
      <ErrorState
        message={
          error instanceof Error
            ? error.message
            : '학습 Job 목록을 불러오지 못했습니다.'
        }
        onRetry={() => void refetch()}
      />
    )
  }

  if (!jobs || jobs.length === 0) {
    return (
      <EmptyState
        title="학습 Job이 없습니다"
        description="위 폼에서 학습 Job을 생성하면 여기에 표시됩니다."
      />
    )
  }

  return (
    <div className={styles.tableWrapper}>
      <table className={styles.table}>
        <thead>
          <tr className={styles.headerRow}>
            <th className={styles.th}>모델 / Job ID</th>
            <th className={styles.th}>데이터셋</th>
            <th className={styles.th}>Task</th>
            <th className={styles.th}>상태</th>
            <th className={styles.th}>생성 일시</th>
            <th className={styles.th}>완료 일시</th>
            <th className={styles.th}>결과</th>
          </tr>
        </thead>
        <tbody>
          {jobs.map((job) => (
            <tr
              key={job.job_id}
              className={styles.bodyRow}
              onClick={() => onSelectJob(job.job_id)}
            >
              <td className={styles.td}>
                <span className={styles.modelName}>{job.model_name}</span>
                <span className={styles.jobId}>{job.job_id}</span>
              </td>
              <td className={styles.td}>
                <span className={styles.datasetId}>{job.dataset_id}</span>
              </td>
              <td className={styles.td}>
                <TaskBadge task={job.task as TrainingTask} />
              </td>
              <td className={styles.td}>
                <StatusBadge
                  variant={STATUS_VARIANT[job.status as JobStatus] ?? 'neutral'}
                  label={STATUS_LABEL[job.status as JobStatus] ?? job.status}
                />
              </td>
              <td className={`${styles.td} ${styles.dateCell}`}>
                {formatDate(job.created_at)}
              </td>
              <td className={`${styles.td} ${styles.dateCell}`}>
                {job.finished_at ? formatDate(job.finished_at) : '—'}
              </td>
              <td className={styles.td}>
                {job.result_model_name && job.result_version ? (
                  <span className={styles.result}>
                    <span className={styles.resultName}>
                      {job.result_model_name}
                    </span>
                    <span className={styles.resultVersion}>
                      {job.result_version}
                    </span>
                  </span>
                ) : job.status === 'failed' ? (
                  <span className={styles.failedText}>실패</span>
                ) : (
                  <span className={styles.pendingText}>—</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
