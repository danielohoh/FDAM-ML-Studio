import { useEffect, useState } from 'react'
import { useModelDetail, usePromoteModel, useArchiveModel } from '../hooks/useModels'
import {
  ALGORITHM_LABEL,
  METRIC_LABEL,
  STATUS_LABEL,
  STATUS_VARIANT,
  TASK_DISPLAY_METRICS,
  TASK_LABEL,
  type FeatureSchema,
  type ModelStatus,
  type TrainingTask,
} from '@/entities/model/model/types'
import { StatusBadge } from '@/shared/ui/Badge/StatusBadge'
import { ErrorState, Spinner } from '@/shared/ui/States'
import styles from './ModelDetailModal.module.css'

interface ModelDetailModalProps {
  modelName: string
  version: string
  onClose: () => void
}

function formatDate(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString('ko-KR')
}

function formatMetricValue(key: string, value: unknown): string {
  const n = Number(value)
  if (value == null || Number.isNaN(n)) return '-'
  if (key === 'anomaly_ratio') return `${(n * 100).toFixed(2)}%`
  if (['rmse', 'mae', 'mse'].includes(key))
    return n.toLocaleString('ko-KR', { maximumFractionDigits: 4 })
  return n.toFixed(4)
}

/** Coerce any unknown value to a safe FeatureSchema with empty-array fallbacks. */
function toSafeSchema(obj: unknown): FeatureSchema | null {
  if (typeof obj !== 'object' || obj === null) return null
  const s = obj as Record<string, unknown>
  if (!Array.isArray(s.numeric_features)) return null
  return {
    numeric_features:    Array.isArray(s.numeric_features)    ? (s.numeric_features    as string[]) : [],
    categorical_features:Array.isArray(s.categorical_features)? (s.categorical_features as string[]) : [],
    excluded_features:   Array.isArray(s.excluded_features)   ? (s.excluded_features   as string[]) : [],
    leakage_warnings:    Array.isArray(s.leakage_warnings)    ? (s.leakage_warnings    as string[]) : [],
    total_feature_count: typeof s.total_feature_count === 'number' ? s.total_feature_count : 0,
  }
}

export function ModelDetailModal({
  modelName,
  version,
  onClose,
}: ModelDetailModalProps) {
  const { data: model, isLoading, isError, error, refetch } = useModelDetail(
    modelName,
    version,
  )
  const promote = usePromoteModel()
  const archive = useArchiveModel()

  const [actionPending, setActionPending] = useState<'promote' | 'archive' | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  // Body scroll lock + Escape key
  useEffect(() => {
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handler)
    return () => {
      document.body.style.overflow = prev
      document.removeEventListener('keydown', handler)
    }
  }, [onClose])

  async function handlePromote() {
    setActionPending('promote')
    setActionError(null)
    try {
      await promote.mutateAsync({ modelName, version })
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : '승격 중 오류가 발생했습니다.',
      )
    } finally {
      setActionPending(null)
    }
  }

  async function handleArchive() {
    setActionPending('archive')
    setActionError(null)
    try {
      await archive.mutateAsync({ modelName, version })
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : '아카이브 중 오류가 발생했습니다.',
      )
    } finally {
      setActionPending(null)
    }
  }

  // Use updated model data after mutation (re-fetched via invalidation)
  const status = (model?.status ?? '') as ModelStatus
  const showPromote = status !== 'production'
  const showArchive = status !== 'archived'

  const safeMetrics: Record<string, number> = model?.metrics ?? {}
  const displayMetrics = model
    ? (TASK_DISPLAY_METRICS[model.task] ?? Object.keys(safeMetrics))
    : []
  const typedSchema = toSafeSchema(model?.feature_schema)

  return (
    <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className={styles.header}>
          <div className={styles.headerTitle}>
            <h2 className={styles.title}>
              {model?.model_name ?? modelName}
              <span className={styles.versionTag}>{version}</span>
            </h2>
            {model && (
              <StatusBadge
                variant={STATUS_VARIANT[status] ?? 'neutral'}
                label={STATUS_LABEL[status] ?? status}
              />
            )}
          </div>
          <button className={styles.closeButton} onClick={onClose} aria-label="닫기">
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

          {model && !isLoading && (
            <>
              {/* ── 기본 정보 ── */}
              <p className={styles.sectionTitle}>기본 정보</p>
              <div className={styles.infoGrid}>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>모델 이름</span>
                  <span className={styles.infoValue}>{model.model_name}</span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>버전</span>
                  <span className={styles.infoValueMono}>{model.version}</span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>작업 유형</span>
                  <span className={styles.infoValue}>
                    {TASK_LABEL[model.task as TrainingTask] ?? model.task}
                  </span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>알고리즘</span>
                  <span className={styles.infoValue}>
                    {ALGORITHM_LABEL[model.algorithm] ?? model.algorithm}
                  </span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>생성 일시</span>
                  <span className={styles.infoValue}>{formatDate(model.created_at)}</span>
                </div>
                <div className={styles.infoItem}>
                  <span className={styles.infoLabel}>모델 경로</span>
                  <span className={styles.infoValueMono}>
                    {model.model_dir
                      ? model.model_dir.split('/').slice(-3).join('/')
                      : '—'}
                  </span>
                </div>
              </div>

              {/* ── 성능 지표 ── */}
              <p className={styles.sectionTitle}>성능 지표</p>
              <div className={styles.metricsGrid}>
                {displayMetrics
                  .filter((k) => k in safeMetrics)
                  .map((key) => (
                    <div
                      key={key}
                      className={`${styles.metricCard} ${
                        key === model.primary_metric ? styles.primaryMetric : ''
                      }`}
                    >
                      <span className={styles.metricKey}>
                        {METRIC_LABEL[key] ?? key}
                        {key === model.primary_metric && (
                          <span className={styles.starMark}> ★</span>
                        )}
                      </span>
                      <span className={styles.metricVal}>
                        {formatMetricValue(key, safeMetrics[key])}
                      </span>
                    </div>
                  ))}
              </div>

              {/* Extra metrics not in display list */}
              {Object.keys(safeMetrics).filter(
                (k) => !displayMetrics.includes(k),
              ).length > 0 && (
                <details className={styles.extraMetrics}>
                  <summary className={styles.extraSummary}>기타 지표 더 보기</summary>
                  <div className={styles.metricsGrid}>
                    {Object.entries(safeMetrics)
                      .filter(([k]) => !displayMetrics.includes(k))
                      .map(([key, val]) => (
                        <div key={key} className={styles.metricCard}>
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

              {/* ── 특성 정보 ── */}
              {typedSchema && (
                <>
                  <p className={styles.sectionTitle}>특성 정보</p>
                  <div className={styles.featureGrid}>
                    <div className={styles.featureItem}>
                      <span className={styles.featureLabel}>
                        수치형 특성 ({typedSchema.numeric_features.length})
                      </span>
                      <span className={styles.featureList}>
                        {typedSchema.numeric_features.join(', ') || '없음'}
                      </span>
                    </div>
                    <div className={styles.featureItem}>
                      <span className={styles.featureLabel}>
                        범주형 특성 ({typedSchema.categorical_features.length})
                      </span>
                      <span className={styles.featureList}>
                        {typedSchema.categorical_features.join(', ') || '없음'}
                      </span>
                    </div>
                    {typedSchema.excluded_features.length > 0 && (
                      <div className={styles.featureItem}>
                        <span className={styles.featureLabel}>
                          제외된 컬럼 ({typedSchema.excluded_features.length})
                        </span>
                        <span className={styles.featureList}>
                          {typedSchema.excluded_features.join(', ')}
                        </span>
                      </div>
                    )}
                    <div className={styles.featureItem}>
                      <span className={styles.featureLabel}>전체 특성 수</span>
                      <span className={styles.featureCount}>
                        {typedSchema.total_feature_count}개
                      </span>
                    </div>
                    {typedSchema.leakage_warnings.length > 0 && (
                      <div className={`${styles.featureItem} ${styles.warningItem}`}>
                        <span className={styles.featureLabel}>⚠️ 누수 경고</span>
                        <ul className={styles.warnList}>
                          {typedSchema.leakage_warnings.map((w, i) => (
                            <li key={i}>{w}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                </>
              )}

              {/* ── 작업 버튼 ── */}
              {(showPromote || showArchive) && (
                <>
                  <p className={styles.sectionTitle}>작업</p>
                  <div className={styles.actionArea}>
                    {actionError && (
                      <div className={styles.actionError}>⚠️ {actionError}</div>
                    )}
                    <div className={styles.actionButtons}>
                      {showPromote && (
                        <button
                          className={styles.promoteBtn}
                          disabled={actionPending !== null}
                          onClick={() => void handlePromote()}
                        >
                          {actionPending === 'promote' ? (
                            <><Spinner size="sm" />&nbsp;승격 중…</>
                          ) : (
                            '🚀 Production으로 승격'
                          )}
                        </button>
                      )}
                      {showArchive && (
                        <button
                          className={styles.archiveBtn}
                          disabled={actionPending !== null}
                          onClick={() => void handleArchive()}
                        >
                          {actionPending === 'archive' ? (
                            <><Spinner size="sm" />&nbsp;보관 중…</>
                          ) : (
                            '📦 아카이브'
                          )}
                        </button>
                      )}
                    </div>
                    {showPromote && (
                      <p className={styles.actionHint}>
                        production으로 승격하면 예측 API 호출 시 이 버전이 기본으로 사용됩니다.
                        기존 production 버전은 staging으로 자동 변경됩니다.
                      </p>
                    )}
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
