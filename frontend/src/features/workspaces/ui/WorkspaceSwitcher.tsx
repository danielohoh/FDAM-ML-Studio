import { useEffect, useState } from 'react'
import { useWorkspaces } from '../hooks/useWorkspaces'
import styles from './WorkspaceSwitcher.module.css'

const LS_KEY = 'fdam_workspace_id'

function getStoredWorkspaceId(): string {
  try {
    return localStorage.getItem(LS_KEY) ?? 'default'
  } catch {
    return 'default'
  }
}

function setStoredWorkspaceId(id: string): void {
  try {
    localStorage.setItem(LS_KEY, id)
  } catch {
    // ignore
  }
}

export function WorkspaceSwitcher() {
  const { data: workspaces, isLoading } = useWorkspaces()
  const [selected, setSelected] = useState(getStoredWorkspaceId)

  // Sync localStorage when selection changes
  useEffect(() => {
    setStoredWorkspaceId(selected)
  }, [selected])

  // If stored workspace doesn't exist in the list, reset to default
  useEffect(() => {
    if (workspaces && workspaces.length > 0) {
      const exists = workspaces.some((w) => w.workspace_id === selected)
      if (!exists) {
        const defaultWs = workspaces.find((w) => w.workspace_id === 'default')
        setSelected(defaultWs?.workspace_id ?? workspaces[0].workspace_id)
      }
    }
  }, [workspaces, selected])

  const currentLabel =
    workspaces?.find((w) => w.workspace_id === selected)?.workspace_name ??
    '기본 워크스페이스'

  return (
    <div className={styles.switcher}>
      <span className={styles.label}>워크스페이스</span>
      {isLoading ? (
        <span className={styles.loading}>로딩 중…</span>
      ) : !workspaces || workspaces.length === 0 ? (
        <span className={styles.empty}>없음</span>
      ) : (
        <select
          className={styles.select}
          value={selected}
          onChange={(e) => setSelected(e.target.value)}
        >
          {workspaces.map((ws) => (
            <option key={ws.workspace_id} value={ws.workspace_id}>
              {ws.workspace_name}
            </option>
          ))}
        </select>
      )}
      <span className={styles.current} title={currentLabel}>
        🏢 {currentLabel}
      </span>
    </div>
  )
}

/** Read the currently selected workspace ID from localStorage. */
export function getSelectedWorkspaceId(): string {
  return getStoredWorkspaceId()
}
