import { useState } from 'react'
import { ModelCard } from '@/features/models/ui/ModelCard'
import { ModelVersionsModal } from '@/features/models/ui/ModelVersionsModal'
import { ModelDetailModal } from '@/features/models/ui/ModelDetailModal'
import { useModels } from '@/features/models/hooks/useModels'
import { EmptyState, ErrorState, PageSpinner, RenderErrorBoundary } from '@/shared/ui/States'
import styles from './ModelsPage.module.css'

export default function ModelsPage() {
  // Selected model name → opens ModelVersionsModal
  const [selectedModel, setSelectedModel] = useState<string | null>(null)
  // Selected version → opens ModelDetailModal (hides versions modal)
  const [selectedDetail, setSelectedDetail] = useState<{
    modelName: string
    version: string
  } | null>(null)

  const { data: models, isLoading, isError, error, refetch } = useModels()

  if (isLoading) return <PageSpinner />

  if (isError) {
    return (
      <ErrorState
        message={
          error instanceof Error
            ? error.message
            : '모델 목록을 불러오지 못했습니다.'
        }
        onRetry={() => void refetch()}
      />
    )
  }

  // ── Stats ──────────────────────────────────────────────────────────────────
  const totalModels = models?.length ?? 0
  const productionCount =
    models?.filter((m) => m.production_version !== null).length ?? 0
  const archivedCount =
    models?.filter((m) => m.latest_status === 'archived').length ?? 0

  return (
    <div className={styles.page}>
      {/* Page header */}
      <div className={styles.pageHeader}>
        <div>
          <h1 className={styles.pageTitle}>모델 레지스트리</h1>
          <p className={styles.pageSubtitle}>
            학습된 모델 버전을 관리하고 production 버전을 지정합니다.
            모델 카드를 클릭하면 버전 목록과 상세 정보를 확인할 수 있습니다.
          </p>
        </div>
      </div>

      {/* Summary stats */}
      {totalModels > 0 && (
        <div className={styles.statsBar}>
          <div className={styles.statItem}>
            <span className={styles.statValue}>{totalModels}</span>
            <span className={styles.statLabel}>전체 모델</span>
          </div>
          <div className={styles.statDivider} />
          <div className={styles.statItem}>
            <span className={`${styles.statValue} ${styles.statProduction}`}>
              {productionCount}
            </span>
            <span className={styles.statLabel}>Production</span>
          </div>
          <div className={styles.statDivider} />
          <div className={styles.statItem}>
            <span className={`${styles.statValue} ${styles.statArchived}`}>
              {archivedCount}
            </span>
            <span className={styles.statLabel}>아카이브</span>
          </div>
        </div>
      )}

      {/* Model list */}
      {!models || models.length === 0 ? (
        <EmptyState
          title="등록된 모델이 없습니다"
          description="학습 Job을 실행하면 모델이 여기에 등록됩니다."
        />
      ) : (
        <>
          <div className={styles.listHeader}>
            <p className={styles.listCount}>총 {models.length}개 모델</p>
          </div>
          <div className={styles.modelGrid}>
            {models.map((model) => (
              <ModelCard
                key={model.model_name}
                model={model}
                onClick={() => setSelectedModel(model.model_name)}
              />
            ))}
          </div>
        </>
      )}

      {/* ModelVersionsModal — shown when model selected, hidden when detail opens */}
      {selectedModel && !selectedDetail && (
        <RenderErrorBoundary onError={() => setSelectedModel(null)}>
          <ModelVersionsModal
            modelName={selectedModel}
            onSelectVersion={(version) =>
              setSelectedDetail({ modelName: selectedModel, version })
            }
            onClose={() => setSelectedModel(null)}
          />
        </RenderErrorBoundary>
      )}

      {/* ModelDetailModal — z-index 1100, stacks above versions modal */}
      {selectedDetail && (
        <RenderErrorBoundary onError={() => setSelectedDetail(null)}>
          <ModelDetailModal
            modelName={selectedDetail.modelName}
            version={selectedDetail.version}
            onClose={() => setSelectedDetail(null)}
          />
        </RenderErrorBoundary>
      )}
    </div>
  )
}
