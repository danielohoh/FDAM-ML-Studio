import { useState } from 'react'
import { useDatasets } from '@/features/datasets/hooks/useDatasets'
import { DatasetUploadModal } from '@/features/datasets/ui/DatasetUploadModal'
import { DatasetDetailModal } from '@/features/datasets/ui/DatasetDetailModal'
import { Card } from '@/shared/ui/Card/Card'
import { EmptyState, ErrorState, PageSpinner } from '@/shared/ui/States'
import styles from './DatasetsPage.module.css'

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('ko-KR', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
  })
}

export default function DatasetsPage() {
  const [uploadOpen, setUploadOpen] = useState(false)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const { data: datasets, isLoading, isError, error, refetch } = useDatasets()

  if (isLoading) return <PageSpinner />

  if (isError) {
    return (
      <ErrorState
        message={
          error instanceof Error ? error.message : '데이터셋 목록을 불러오지 못했습니다.'
        }
        onRetry={() => void refetch()}
      />
    )
  }

  return (
    <div className={styles.page}>
      {/* Page Header */}
      <div className={styles.pageHeader}>
        <div className={styles.headerLeft}>
          <h1 className={styles.pageTitle}>데이터셋</h1>
          <p className={styles.pageSubtitle}>
            CSV를 업로드하면 FDAM ML Studio가 컬럼 구조를 분석하고
            학습 가능한 데이터셋으로 등록합니다.
          </p>
        </div>
        <button
          className={styles.uploadButton}
          onClick={() => setUploadOpen(true)}
        >
          <span>＋</span> 새 데이터셋 업로드
        </button>
      </div>

      {/* List */}
      {datasets && datasets.length === 0 ? (
        <EmptyState
          title="등록된 데이터셋이 없습니다"
          description="CSV 파일을 업로드하면 여기에 표시됩니다."
          action={
            <button
              style={{
                padding: '10px 24px',
                background: 'var(--color-primary)',
                color: '#fff',
                borderRadius: 'var(--radius-sm)',
                fontSize: 'var(--font-size-sm)',
                fontWeight: 600,
                cursor: 'pointer',
              }}
              onClick={() => setUploadOpen(true)}
            >
              첫 데이터셋 업로드
            </button>
          }
        />
      ) : (
        <>
          <p className={styles.listHeader}>
            총 {datasets?.length ?? 0}개의 데이터셋
          </p>
          <div className={styles.listGrid}>
            {datasets?.map((ds) => (
              <Card
                key={ds.dataset_id}
                hoverable
                onClick={() => setSelectedId(ds.dataset_id)}
              >
                 <div className={styles.datasetCard}>
                   <div className={styles.cardTop}>
                     <span className={styles.cardName}>{ds.dataset_name}</span>
                     <span className={styles.cardArrow}>→</span>
                   </div>
                   <span className={styles.cardId}>{ds.dataset_id}</span>
                   <div className={styles.cardMeta}>
                     <span className={styles.metaItem}>
                       📊 {ds.row_count.toLocaleString()} 행
                     </span>
                     <span className={styles.metaDivider}>·</span>
                     <span className={styles.metaItem}>
                       {ds.column_count} 열
                     </span>
                     <span className={styles.metaDivider}>·</span>
                     <span className={styles.metaItem}>
                       {ds.source_type.toUpperCase()}
                     </span>
                   </div>
                   {/* Phase 6-G: context badges */}
                   {(ds.workspace_id || ds.template_id || ds.model_type_code) && (
                     <div className={styles.contextBadges}>
                       {ds.workspace_id && (
                         <span className={styles.ctxBadge} title="워크스페이스">🏢 {ds.workspace_id}</span>
                       )}
                       {ds.template_id && (
                         <span className={styles.ctxBadge} title="변수 템플릿">📋 {ds.template_id}</span>
                       )}
                       {ds.model_type_code && (
                         <span className={styles.ctxBadge} title="모델 타입">🔖 {ds.model_type_code}</span>
                       )}
                     </div>
                   )}
                   <span className={styles.cardDate}>{formatDate(ds.created_at)}</span>
                 </div>
              </Card>
            ))}
          </div>
        </>
      )}

      {/* Upload Modal */}
      {uploadOpen && (
        <DatasetUploadModal onClose={() => setUploadOpen(false)} />
      )}

      {/* Detail Modal */}
      {selectedId && (
        <DatasetDetailModal
          datasetId={selectedId}
          onClose={() => setSelectedId(null)}
        />
      )}
    </div>
  )
}
