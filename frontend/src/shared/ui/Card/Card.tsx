import type { ReactNode, MouseEventHandler } from 'react'
import styles from './Card.module.css'

interface CardProps {
  children: ReactNode
  padding?: 'sm' | 'md' | 'lg'
  hoverable?: boolean
  onClick?: MouseEventHandler<HTMLDivElement>
  className?: string
}

export function Card({
  children,
  padding = 'md',
  hoverable = false,
  onClick,
  className = '',
}: CardProps) {
  return (
    <div
      className={[
        styles.card,
        styles[padding],
        hoverable ? styles.hoverable : '',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
      onClick={onClick}
      role={onClick ? 'button' : undefined}
      tabIndex={onClick ? 0 : undefined}
    >
      {children}
    </div>
  )
}
