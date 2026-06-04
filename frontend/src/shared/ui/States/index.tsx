import { Component, type ErrorInfo, type ReactNode } from 'react'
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

// ── Error Boundary ──────────────────────────────────────────────────────────
interface ErrorBoundaryProps {
  children: ReactNode
  /** What to show when children throw. Defaults to a generic ErrorState. */
  fallback?: ReactNode
  /** Called when the boundary catches an error — useful for "close modal". */
  onError?: () => void
}

interface ErrorBoundaryState {
  error: Error | null
}

/**
 * Class-based ErrorBoundary — catches runtime render errors in ``children``
 * so they don't kill the entire React tree.
 *
 * Usage:
 *   <RenderErrorBoundary fallback={<ErrorState message="..." />}>
 *     <SomeFragileModal />
 *   </RenderErrorBoundary>
 */
export class RenderErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('[RenderErrorBoundary]', error, info.componentStack)
    this.props.onError?.()
  }

  render() {
    if (this.state.error) {
      return (
        this.props.fallback ?? (
          <div className={styles.container}>
            <span className={styles.icon}>⚠️</span>
            <p className={styles.message}>
              화면 렌더링 중 오류가 발생했습니다.
            </p>
            <button
              className={styles.retryButton}
              onClick={() => this.setState({ error: null })}
            >
              다시 시도
            </button>
          </div>
        )
      )
    }
    return this.props.children
  }
}
