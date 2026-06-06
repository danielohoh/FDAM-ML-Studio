import { NavLink } from 'react-router-dom'
import { WorkspaceSwitcher } from '@/features/workspaces/ui/WorkspaceSwitcher'
import styles from './Sidebar.module.css'

interface NavItem {
  to: string
  icon: string
  label: string
}

const NAV_ITEMS: NavItem[] = [
  { to: '/dashboard',   icon: '🏠', label: '대시보드' },
  { to: '/workspace',   icon: '🏢', label: '워크스페이스' },
  { to: '/companies',         icon: '🏭', label: '고객사/브랜드' },
  { to: '/feature-templates', icon: '📋', label: '변수 템플릿' },
  { to: '/datasets',          icon: '📁', label: '데이터셋' },
  { to: '/training',    icon: '🔧', label: '학습' },
  { to: '/models',      icon: '🤖', label: '모델' },
  { to: '/predictions', icon: '🔮', label: '예측' },
  { to: '/settings',    icon: '⚙️', label: '설정' },
]

export function Sidebar() {
  return (
    <aside className={styles.sidebar}>
      <div className={styles.logoArea}>
        <span className={styles.logoIcon}>🧠</span>
        <span className={styles.logoText}>FDAM ML Studio</span>
      </div>

      <WorkspaceSwitcher />

      <nav className={styles.nav}>
        {NAV_ITEMS.map(({ to, icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `${styles.navItem} ${isActive ? styles.navItemActive : ''}`
            }
          >
            <span className={styles.navIcon}>{icon}</span>
            {label}
          </NavLink>
        ))}
      </nav>

      <div className={styles.footer}>
        <span className={styles.version}>v0.1.0 · Phase 6-F</span>
      </div>
    </aside>
  )
}
