import styles from './StatusBadge.module.css'

type Variant = 'success' | 'warning' | 'danger' | 'info' | 'neutral'

interface StatusBadgeProps {
  variant: Variant
  label: string
}

export function StatusBadge({ variant, label }: StatusBadgeProps) {
  return (
    <span className={`${styles.badge} ${styles[variant]}`}>
      <span className={styles.dot} />
      {label}
    </span>
  )
}
