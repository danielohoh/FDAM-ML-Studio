import {
  ALGORITHM_LABEL,
  METRIC_LABEL,
  STATUS_LABEL,
  STATUS_VARIANT,
  TASK_LABEL,
  type ModelSummary,
  type ModelStatus,
  type TrainingTask,
} from '@/entities/model/model/types'
import { StatusBadge } from '@/shared/ui/Badge/StatusBadge'
import { Card } from '@/shared/ui/Card/Card'
import styles from './ModelCard.module.css'

interface ModelCardProps {
  model: ModelSummary
  onClick: () => void
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('ko-KR', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

function formatMetricValue(value: number): string {
  return value.toFixed(4)
}

export function ModelCard({ model, onClick }: ModelCardProps) {
  const isProduction = model.production_version !== null
  const status = model.latest_status as ModelStatus

  return (
    <Card hoverable onClick={onClick} className={isProduction ? styles.productionCard : ''}>
      <div className={styles.cardBody}>
        {/* Top: name + status */}
        <div className={styles.cardTop}>
          <div className={styles.nameGroup}>
            {isProduction && <span className={styles.productionDot} title="Production 버전 있음" />}
            <span className={styles.modelName}>{model.model_name}</span>
          </div>
          <span className={styles.cardArrow}>→</span>
        </div>

        {/* Task badge + algorithm */}
        <div className={styles.metaRow}>
          <span className={styles.taskBadge}>
            {TASK_LABEL[model.task as TrainingTask] ?? model.task}
          </span>
          <span className={styles.algorithm}>
            {ALGORITHM_LABEL[model.latest_algorithm] ?? model.latest_algorithm}
          </span>
        </div>

        {/* Versions info */}
        <div className={styles.versionsRow}>
          <div className={styles.versionItem}>
            <span className={styles.versionLabel}>최신</span>
            <span className={styles.versionValue}>{model.latest_version}</span>
            <StatusBadge
              variant={STATUS_VARIANT[status] ?? 'neutral'}
              label={STATUS_LABEL[status] ?? status}
            />
          </div>
          {model.production_version && (
            <div className={styles.versionItem}>
              <span className={styles.versionLabel}>Production</span>
              <span className={styles.versionValueProd}>{model.production_version}</span>
            </div>
          )}
        </div>

        {/* Primary metric */}
        <div className={styles.metricRow}>
          <span className={styles.metricKey}>
            {METRIC_LABEL[model.latest_primary_metric] ?? model.latest_primary_metric}
          </span>
          <span className={styles.metricVal}>
            {formatMetricValue(model.latest_primary_value)}
          </span>
        </div>

        {/* Footer: version count + date */}
        <div className={styles.cardFooter}>
          <span className={styles.footerItem}>
            {model.version_count}개 버전
          </span>
          <span className={styles.footerDivider}>·</span>
          <span className={styles.footerItem}>
            {formatDate(model.latest_created_at)}
          </span>
        </div>
      </div>
    </Card>
  )
}
