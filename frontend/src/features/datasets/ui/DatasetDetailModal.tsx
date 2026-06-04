import { useEffect, useState } from 'react'
import { useDataset, useDatasetPreview } from '../hooks/useDatasets'
import { DatasetPreviewTable } from './DatasetPreviewTable'
import { PREVIEW_LIMITS, type PreviewLimit } from '@/entities/dataset/model/types'
import { ErrorState, Spinner } from '@/shared/ui/States'
import styles from './DatasetDetailModal.module.css'

interface DatasetDetailModalProps {
  datasetId: string
  onClose: () => void
}

type Tab = 'info' | 'preview'

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString('ko-KR')
}

function formatMissing(ratio: number): string {
  return `${(ratio * 100).toFixed(1)}%`
}

export function DatasetDetailModal({ datasetId, onClose }: DatasetDetailModalProps) {
  const [activeTab, setActiveTab] = useState<Tab>('info')
  const [limit, setLimit] = useState<PreviewLimit>(10)

  const { data: detail, isLoading, isError, error, refetch } = useDataset(datasetId)
  const {
    data: preview,
    isLoading: previewLoading,
    isError: previewError,
    error: previewErr,
    refetch: refetchPreview,
  } = useDatasetPreview(datasetId, limit)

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
          <h2 className={styles.title}>
            {detail?.dataset_name ?? '데이터셋 상세'}
          </h2>
          <button className={styles.closeButton} onClick={onClose} aria-label="닫기">
            ×
          </button>
        </div>

        {/* Tabs */}
        <div className={styles.tabs}>
          {(['info', 'preview'] as Tab[]).map((tab) => (
            <button
              key={tab}
              className={`${styles.tab} ${activeTab === tab ? styles.tabActive : ''}`}
              onClick={() => setActiveTab(tab)}
            >
              {tab === 'info' ? '기본 정보' : '미리보기'}
            </button>
          ))}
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
              message={error instanceof Error ? error.message : '데이터를 불러오지 못했습니다.'}
              onRetry={() => void refetch()}
            />
          )}

          {detail && !isLoading && !isError && (
            <>
              {/* ── 기본 정보 탭 ── */}
              {activeTab === 'info' && (
                <>
                  <div className={styles.infoGrid}>
                    <div className={styles.infoItem}>
                      <span className={styles.infoLabel}>데이터셋 ID</span>
                      <span className={styles.infoValueMono}>{detail.dataset_id}</span>
                    </div>
                    <div className={styles.infoItem}>
                      <span className={styles.infoLabel}>원본 파일명</span>
                      <span className={styles.infoValue}>{detail.original_filename}</span>
                    </div>
                    <div className={styles.infoItem}>
                      <span className={styles.infoLabel}>행 수</span>
                      <span className={styles.infoValue}>
                        {detail.row_count.toLocaleString()} 행
                      </span>
                    </div>
                    <div className={styles.infoItem}>
                      <span className={styles.infoLabel}>열 수</span>
                      <span className={styles.infoValue}>{detail.column_count} 열</span>
                    </div>
                    <div className={styles.infoItem}>
                      <span className={styles.infoLabel}>파일 유형</span>
                      <span className={styles.infoValue}>{detail.source_type.toUpperCase()}</span>
                    </div>
                    <div className={styles.infoItem}>
                      <span className={styles.infoLabel}>생성 일시</span>
                      <span className={styles.infoValue}>{formatDate(detail.created_at)}</span>
                    </div>
                    <div className={styles.infoItem}>
                      <span className={styles.infoLabel}>생성자</span>
                      <span className={styles.infoValue}>{detail.created_by}</span>
                    </div>
                    <div className={styles.infoItem}>
                      <span className={styles.infoLabel}>파일 해시 (SHA-256)</span>
                      <span className={styles.infoValueMono}>
                        {detail.file_hash.slice(0, 16)}…
                      </span>
                    </div>
                  </div>

                  {/* Schema table */}
                  <p className={styles.sectionTitle}>컬럼 구조</p>
                  <div className={styles.schemaWrapper}>
                    <table className={styles.schemaTable}>
                      <thead>
                        <tr>
                          <th>컬럼명</th>
                          <th>유형</th>
                          <th>결측률</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(detail.schema_json).map(([col, dtype]) => {
                          const missing = detail.missing_summary[col] ?? 0
                          return (
                            <tr key={col}>
                              <td className={styles.colName}>{col}</td>
                              <td>
                                <span className={styles.dtypeBadge}>{dtype}</span>
                              </td>
                              <td
                                className={missing > 0.1 ? styles.missingHigh : undefined}
                              >
                                {missing > 0 ? formatMissing(missing) : '—'}
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                </>
              )}

              {/* ── 미리보기 탭 ── */}
              {activeTab === 'preview' && (
                <>
                  <div className={styles.previewHeader}>
                    <span className={styles.limitLabel}>표시 행 수</span>
                    <select
                      className={styles.limitSelect}
                      value={limit}
                      onChange={(e) =>
                        setLimit(Number(e.target.value) as PreviewLimit)
                      }
                    >
                      {PREVIEW_LIMITS.map((l) => (
                        <option key={l} value={l}>
                          {l}개
                        </option>
                      ))}
                    </select>
                    {preview && (
                      <span className={styles.previewMeta}>
                        전체 {detail.row_count.toLocaleString()}행 중 {preview.preview_limit}행 표시
                      </span>
                    )}
                  </div>

                  {previewLoading && (
                    <div className={styles.loadingCenter}>
                      <Spinner />
                    </div>
                  )}

                  {previewError && !previewLoading && (
                    <ErrorState
                      message={
                        previewErr instanceof Error
                          ? previewErr.message
                          : '미리보기를 불러오지 못했습니다.'
                      }
                      onRetry={() => void refetchPreview()}
                    />
                  )}

                  {preview && !previewLoading && !previewError && (
                    <DatasetPreviewTable
                      columns={preview.columns}
                      rows={preview.rows}
                    />
                  )}
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
