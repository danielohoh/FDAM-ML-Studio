import { Fragment, useEffect, useState } from 'react'
import { useModelVersions, usePromoteModel, useArchiveModel } from '../hooks/useModels'
import {
  ALGORITHM_LABEL,
  METRIC_LABEL,
  STATUS_LABEL,
  STATUS_VARIANT,
  TASK_LABEL,
  type ModelStatus,
  type TrainingTask,
} from '@/entities/model/model/types'
import { StatusBadge } from '@/shared/ui/Badge/StatusBadge'
import { ErrorState, Spinner } from '@/shared/ui/States'
import styles from './ModelVersionsModal.module.css'

interface ModelVersionsModalProps {
  modelName: string
  onSelectVersion: (version: string) => void
  onClose: () => void
}

function formatDate(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('ko-KR', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatMetricValue(key: string, value: unknown): string {
  const n = Number(value)
  if (value == null || Number.isNaN(n)) return '-'
  if (key === 'anomaly_ratio') return `${(n * 100).toFixed(2)}%`
  if (['rmse', 'mae', 'mse'].includes(key))
    return n.toLocaleString('ko-KR', { maximumFractionDigits: 4 })
  return n.toFixed(4)
}

export function ModelVersionsModal({
  modelName,
  onSelectVersion,
  onClose,
}: ModelVersionsModalProps) {
  const { data: versions, isLoading, isError, error, refetch } = useModelVersions(modelName)
  const promote = usePromoteModel()
  const archive = useArchiveModel()

  // Track which row is pending: { version, action }
  const [pending, setPending] = useState<{
    version: string
    action: 'promote' | 'archive'
  } | null>(null)

  // Per-row action error message
  const [actionError, setActionError] = useState<{
    version: string
    message: string
  } | null>(null)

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

  async function handlePromote(version: string) {
    setPending({ version, action: 'promote' })
    setActionError(null)
    try {
      await promote.mutateAsync({ modelName, version })
    } catch (err) {
      setActionError({
        version,
        message:
          err instanceof Error ? err.message : '승격 중 오류가 발생했습니다.',
      })
    } finally {
      setPending(null)
    }
  }

  async function handleArchive(version: string) {
    setPending({ version, action: 'archive' })
    setActionError(null)
    try {
      await archive.mutateAsync({ modelName, version })
    } catch (err) {
      setActionError({
        version,
        message:
          err instanceof Error ? err.message : '아카이브 중 오류가 발생했습니다.',
      })
    } finally {
      setPending(null)
    }
  }

  const isPending = (version: string, action: 'promote' | 'archive') =>
    pending?.version === version && pending.action === action

  return (
    <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className={styles.header}>
          <div>
            <h2 className={styles.title}>{modelName}</h2>
            <p className={styles.subtitle}>버전 목록 — 클릭하면 상세 정보를 확인합니다.</p>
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
                  : '버전 목록을 불러오지 못했습니다.'
              }
              onRetry={() => void refetch()}
            />
          )}

          {versions && versions.length > 0 && (
            <div className={styles.tableWrapper}>
              <table className={styles.table}>
                <thead>
                  <tr className={styles.headerRow}>
                    <th className={styles.th}>버전</th>
                    <th className={styles.th}>상태</th>
                    <th className={styles.th}>알고리즘</th>
                    <th className={styles.th}>Task</th>
                    <th className={styles.th}>지표</th>
                    <th className={styles.th}>생성 일시</th>
                    <th className={styles.th}>작업</th>
                  </tr>
                </thead>
                <tbody>
                  {[...versions].reverse().map((v) => {
                    const status = v.status as ModelStatus
                    const isCurrentPending =
                      pending?.version === v.version
                    const rowError =
                      actionError?.version === v.version
                        ? actionError.message
                        : null

                    // Promote: show for non-production versions
                    const showPromote = status !== 'production'
                    // Archive: show for non-archived versions
                    const showArchive = status !== 'archived'

                    return (
                      <Fragment key={v.version}>
                        <tr
                          className={`${styles.bodyRow} ${status === 'production' ? styles.productionRow : ''}`}
                          onClick={() => onSelectVersion(v.version)}
                        >
                          <td className={styles.td}>
                            <span className={styles.versionMono}>{v.version}</span>
                          </td>
                          <td className={styles.td}>
                            <StatusBadge
                              variant={STATUS_VARIANT[status] ?? 'neutral'}
                              label={STATUS_LABEL[status] ?? status}
                            />
                          </td>
                          <td className={styles.td}>
                            <span className={styles.algorithm}>
                              {ALGORITHM_LABEL[v.algorithm] ?? v.algorithm}
                            </span>
                          </td>
                          <td className={styles.td}>
                            <span className={styles.task}>
                              {TASK_LABEL[v.task as TrainingTask] ?? v.task}
                            </span>
                          </td>
                          <td className={styles.td}>
                            <span className={styles.metricKey}>
                              {METRIC_LABEL[v.primary_metric] ?? v.primary_metric}
                            </span>
                            <span className={styles.metricVal}>
                              {formatMetricValue(v.primary_metric, v.primary_value)}
                            </span>
                          </td>
                          <td className={`${styles.td} ${styles.dateCell}`}>
                            {formatDate(v.created_at)}
                          </td>
                          <td className={styles.td} onClick={(e) => e.stopPropagation()}>
                            <div className={styles.actions}>
                              {showPromote && (
                                <button
                                  className={styles.promoteBtn}
                                  disabled={isCurrentPending}
                                  onClick={() => void handlePromote(v.version)}
                                  title="production으로 승격하면 API 예측 시 기본 모델로 사용됩니다."
                                >
                                  {isPending(v.version, 'promote') ? (
                                    <Spinner size="sm" />
                                  ) : (
                                    '🚀 승격'
                                  )}
                                </button>
                              )}
                              {showArchive && (
                                <button
                                  className={styles.archiveBtn}
                                  disabled={isCurrentPending}
                                  onClick={() => void handleArchive(v.version)}
                                >
                                  {isPending(v.version, 'archive') ? (
                                    <Spinner size="sm" />
                                  ) : (
                                    '📦 보관'
                                  )}
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                        {rowError && (
                          <tr className={styles.errorRow}>
                            <td colSpan={7} className={styles.errorCell}>
                              ⚠️ {rowError}
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}

          {/* Promote hint */}
          <p className={styles.hint}>
            💡 승격하면 해당 버전이 production으로 지정되어 예측 API에서 기본으로 사용됩니다.
            production 모델은 바로 보관할 수 없으며, 다른 버전을 먼저 승격해야 합니다.
          </p>
        </div>
      </div>
    </div>
  )
}
