import type { ReactNode } from 'react'
import styles from './States.module.css'

// ── Spinner ──────────────────────────────────────────────────────────────────
interface SpinnerProps {
  size?: 'sm' | 'md' | 'lg'
}

export function Spinner({ size = 'md' }: SpinnerProps) {
  return (
    <div
      className={`${styles.spinner} ${styles[size]}`}
      aria-label="로딩 중"
      role="status"
    />
  )
}

export function PageSpinner() {
  return (
    <div className={styles.pageCenter}>
      <Spinner size="lg" />
    </div>
  )
}

// ── Error State ──────────────────────────────────────────────────────────────
interface ErrorStateProps {
  message?: string
  onRetry?: () => void
}

export function ErrorState({
  message = '데이터를 불러오지 못했습니다.',
  onRetry,
}: ErrorStateProps) {
  return (
    <div className={styles.container}>
      <span className={styles.icon}>⚠️</span>
      <p className={styles.message}>{message}</p>
      {onRetry && (
        <button className={styles.retryButton} onClick={onRetry}>
          다시 시도
        </button>
      )}
    </div>
  )
}

// ── Empty State ──────────────────────────────────────────────────────────────
interface EmptyStateProps {
  title: string
  description?: string
  action?: ReactNode
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className={styles.container}>
      <span className={styles.icon}>📭</span>
      <p className={styles.title}>{title}</p>
      {description && <p className={styles.message}>{description}</p>}
      {action && <div>{action}</div>}
    </div>
  )
}
