import { useEffect } from 'react'
import { useTrainingJob } from '../hooks/useTraining'
import {
  METRIC_LABEL,
  MODEL_LABEL,
  STATUS_LABEL,
  STATUS_VARIANT,
  TASK_DISPLAY_METRICS,
  TASK_LABEL,
  type JobStatus,
  type TrainingTask,
} from '@/entities/training/model/types'
import { StatusBadge } from '@/shared/ui/Badge/StatusBadge'
import { ErrorState, Spinner } from '@/shared/ui/States'
import styles from './TrainingJobDetailModal.module.css'

interface TrainingJobDetailModalProps {
  jobId: string
  onClose: () => void
}

function formatDate(iso: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('ko-KR')
}

function formatMetricValue(key: string, value: number): string {
  if (key === 'anomaly_ratio') return `${(value * 100).toFixed(2)}%`
  if (['rmse', 'mae'].includes(key))
    return value.toLocaleString('ko-KR', { maximumFractionDigits: 4 })
  return value.toFixed(4)
}

export function TrainingJobDetailModal({
  jobId,
  onClose,
}: TrainingJobDetailModalProps) {
  const { data: job, isLoading, isError, error, refetch } = useTrainingJob(jobId)

  // Body scroll lock + Escape key
  useEffect(() => {
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleEscape)

    return () => {
      document.body.style.overflow = prev
      document.removeEventListener('keydown', handleEscape)
    }
  }, [onClose])

  return (
    <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className={styles.header}>
          <div className={styles.headerTitle}>
            <h2 className={styles.title}>
              {job?.model_name ?? '학습 Job 상세'}
            </h2>
            {job && (
              <StatusBadge
                variant={STATUS_VARIANT[job.status as JobStatus] ?? 'neutral'}
                label={STATUS_LABEL[job.status as JobStatus] ?? job.status}
              />
            )}
          </div>
          <button
            className={styles.closeButton}
            onClick={onClose}
            aria-label="닫기"
          >
            ×
          </button>
        </div>

        {/* Body */}
        <div className={styles.body}>
          {isLoading && (
            <div className={styles.loadingCenter}>
              <Spinner size="lg" />
            </div>
          )}

          {isError && !isLoading && (
            <ErrorState
              message={
                error instanceof Error
                  ? error.message
                  : '데이터를 불러오지 못했습니다.'
              }
              onRetry={() => void refetch()}
            />
          )}

          {job && !isLoading && (
            <>
              {/* ── 기본 정보 ── */}
              <p className={styles.sectionTitle}>기본 정보</p>
              <div className={styles.infoGrid}>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>Job ID</span>
                  <span className={styles.infoValueMono}>{job.job_id}</span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>데이터셋 ID</span>
                  <span className={styles.infoValueMono}>{job.dataset_id}</span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>모델 이름</span>
                  <span className={styles.infoValue}>{job.model_name}</span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>작업 유형</span>
                  <span className={styles.infoValue}>
                    {TASK_LABEL[job.task as TrainingTask] ?? job.task}
                  </span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>타겟 컬럼</span>
                  <span className={styles.infoValue}>{job.target ?? '—'}</span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>선택 모델</span>
                  <span className={styles.infoValue}>
                    {job.selected_models.length > 0
                      ? job.selected_models
                          .map((m) => MODEL_LABEL[m] ?? m)
                          .join(', ')
                      : '—'}
                  </span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>평가 지표</span>
                  <span className={styles.infoValue}>
                    {job.primary_metric
                      ? (METRIC_LABEL[job.primary_metric] ?? job.primary_metric)
                      : '—'}
                  </span>
                </div>
                {job.task === 'classification' && (
                  <div className={styles.infoItem}>
                    <span className={styles.infoLabel}>결정 임계값</span>
                    <span className={styles.infoValue}>{job.threshold}</span>
                  </div>
                )}
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>Production 승격</span>
                  <span className={styles.infoValue}>
                    {job.promote ? '✅ 승격 예정' : '—'}
                  </span>
                </div>
              </div>

              {/* ── 실행 정보 ── */}
              <p className={styles.sectionTitle}>실행 정보</p>
              <div className={styles.infoGrid}>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>생성 일시</span>
                  <span className={styles.infoValue}>
                    {formatDate(job.created_at)}
                  </span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>시작 일시</span>
                  <span className={styles.infoValue}>
                    {formatDate(job.started_at)}
                  </span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>완료 일시</span>
                  <span className={styles.infoValue}>
                    {formatDate(job.finished_at)}
                  </span>
                </div>
              </div>

              {/* ── 결과 (성공 시) ── */}
              {job.status === 'success' &&
                job.result_model_name &&
                job.result_version && (
                  <>
                    <p className={styles.sectionTitle}>학습 결과</p>
                    <div className={styles.resultBanner}>
                      <span className={styles.resultModelName}>
                        {job.result_model_name}
                      </span>
                      <span className={styles.resultVersion}>
                        {job.result_version}
                      </span>
                      {job.metrics_summary?.promoted && (
                        <span className={styles.promotedBadge}>
                          🚀 production 승격됨
                        </span>
                      )}
                    </div>

                    {job.metrics_summary && (
                      <>
                        <p className={styles.metricsTitle}>
                          성능 지표
                          <span className={styles.primaryMetricNote}>
                            ★ = 최고 모델 선택 기준 ({job.metrics_summary.primary_metric})
                          </span>
                        </p>
                        <div className={styles.metricsGrid}>
                          {TASK_DISPLAY_METRICS[job.task as TrainingTask]
                            .filter(
                              (k) =>
                                k in job.metrics_summary!.all_metrics,
                            )
                            .map((key) => (
                              <div
                                key={key}
                                className={`${styles.metricCard} ${
                                  key === job.metrics_summary!.primary_metric
                                    ? styles.primaryMetric
                                    : ''
                                }`}
                              >
                                <span className={styles.metricKey}>
                                  {METRIC_LABEL[key] ?? key}
                                  {key ===
                                    job.metrics_summary!.primary_metric && (
                                    <span className={styles.starMark}> ★</span>
                                  )}
                                </span>
                                <span className={styles.metricVal}>
                                  {formatMetricValue(
                                    key,
                                    job.metrics_summary!.all_metrics[key],
                                  )}
                                </span>
                              </div>
                            ))}
                        </div>

                        {/* All metrics (others not in display list) */}
                        {Object.entries(job.metrics_summary.all_metrics)
                          .filter(
                            ([k]) =>
                              !TASK_DISPLAY_METRICS[
                                job.task as TrainingTask
                              ].includes(k),
                          )
                          .length > 0 && (
                          <details className={styles.extraMetrics}>
                            <summary className={styles.extraSummary}>
                              기타 지표 더 보기
                            </summary>
                            <div className={styles.metricsGrid}>
                              {Object.entries(job.metrics_summary.all_metrics)
                                .filter(
                                  ([k]) =>
                                    !TASK_DISPLAY_METRICS[
                                      job.task as TrainingTask
                                    ].includes(k),
                                )
                                .map(([key, val]) => (
                                  <div
                                    key={key}
                                    className={`${styles.metricCard} ${
                                      key ===
                                      job.metrics_summary!.primary_metric
                                        ? styles.primaryMetric
                                        : ''
                                    }`}
                                  >
                                    <span className={styles.metricKey}>
                                      {METRIC_LABEL[key] ?? key}
                                    </span>
                                    <span className={styles.metricVal}>
                                      {formatMetricValue(key, val)}
                                    </span>
                                  </div>
                                ))}
                            </div>
                          </details>
                        )}
                      </>
                    )}
                  </>
                )}

              {/* ── 오류 (실패 시) ── */}
              {job.status === 'failed' && job.error_message && (
                <>
                  <p className={styles.sectionTitle}>오류 정보</p>
                  <div className={styles.errorBlock}>
                    <span className={styles.errorIcon}>⚠️</span>
                    <p className={styles.errorMessage}>{job.error_message}</p>
                  </div>
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
