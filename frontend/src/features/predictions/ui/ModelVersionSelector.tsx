import { useModels, useModelVersions } from '@/features/models/hooks/useModels'
import { TASK_LABEL, type TrainingTask } from '@/entities/model/model/types'
import { Spinner } from '@/shared/ui/States'
import styles from './ModelVersionSelector.module.css'

interface ModelVersionSelectorProps {
  selectedModel: string
  selectedVersion: string         // "" = auto (production)
  onModelChange: (modelName: string) => void
  onVersionChange: (version: string) => void
}

export function ModelVersionSelector({
  selectedModel,
  selectedVersion,
  onModelChange,
  onVersionChange,
}: ModelVersionSelectorProps) {
  const { data: models, isLoading: modelsLoading } = useModels()
  const { data: versions, isLoading: versionsLoading } = useModelVersions(
    selectedModel || null,
  )

  const selectedModelSummary = models?.find(
    (m) => m.model_name === selectedModel,
  )

  return (
    <div className={styles.container}>
      {/* Model name */}
      <div className={styles.row}>
        <div className={styles.field}>
          <label className={`${styles.label} ${styles.labelRequired}`}>
            모델 선택
          </label>
          <select
            className={styles.select}
            value={selectedModel}
            onChange={(e) => {
              onModelChange(e.target.value)
              onVersionChange('') // reset version on model change
            }}
            disabled={modelsLoading}
          >
            <option value="">
              {modelsLoading ? '모델 로딩 중…' : '모델을 선택하세요'}
            </option>
            {models
              ?.slice()
              .sort((a, b) => {
                // Production models first
                const aProd = a.production_version !== null ? 1 : 0
                const bProd = b.production_version !== null ? 1 : 0
                return bProd - aProd
              })
              .map((m) => (
                <option key={m.model_name} value={m.model_name}>
                  {m.model_name}
                  {m.production_version ? ' ★' : ''}
                </option>
              ))}
          </select>
          {models?.length === 0 && (
            <span className={styles.hint}>
              등록된 모델이 없습니다. 학습 Job을 실행하면 모델이 등록됩니다.
            </span>
          )}
        </div>

        {/* Version */}
        <div className={styles.field}>
          <label className={styles.label}>버전</label>
          <select
            className={styles.select}
            value={selectedVersion}
            onChange={(e) => onVersionChange(e.target.value)}
            disabled={!selectedModel || versionsLoading}
          >
            <option value="">
              {versionsLoading
                ? '버전 로딩 중…'
                : selectedModelSummary?.production_version
                  ? `production 자동 사용 (${selectedModelSummary.production_version})`
                  : 'production 자동 사용'}
            </option>
            {versions?.map((v) => (
              <option key={v.version} value={v.version}>
                {v.version}
                {v.status === 'production' ? ' (production)' : ''}
                {v.status === 'staging' ? ' (staging)' : ''}
                {v.status === 'experiment' ? ' (experiment)' : ''}
                {v.status === 'archived' ? ' (archived)' : ''}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Model info banner */}
      {selectedModelSummary && (
        <div className={styles.infoBanner}>
          {versionsLoading && <Spinner size="sm" />}
          <div className={styles.infoItems}>
            <div className={styles.infoItem}>
              <span className={styles.infoLabel}>Task</span>
              <span className={styles.infoValue}>
                {TASK_LABEL[selectedModelSummary.task as TrainingTask] ??
                  selectedModelSummary.task}
              </span>
            </div>
            {selectedModelSummary.production_version ? (
              <div className={styles.infoItem}>
                <span className={styles.infoLabel}>Production</span>
                <span className={`${styles.infoValue} ${styles.prodVersion}`}>
                  {selectedModelSummary.production_version}
                </span>
              </div>
            ) : (
              <div className={styles.infoItem}>
                <span className={`${styles.infoValue} ${styles.noProd}`}>
                  ⚠️ production 버전 없음 — 버전을 직접 선택해야 합니다.
                </span>
              </div>
            )}
            <div className={styles.infoItem}>
              <span className={styles.infoLabel}>최신</span>
              <span className={styles.infoValue}>
                {selectedModelSummary.latest_version}
              </span>
            </div>
            <div className={styles.infoItem}>
              <span className={styles.infoLabel}>버전 수</span>
              <span className={styles.infoValue}>
                {selectedModelSummary.version_count}개
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
