import { useState } from 'react'
import { Card } from '@/shared/ui/Card/Card'
import { EmptyState, ErrorState, PageSpinner, Spinner } from '@/shared/ui/States'
import {
  useCreateWorkspace,
  useDeleteWorkspace,
  useUpdateWorkspace,
  useWorkspaces,
} from '@/features/workspaces/hooks/useWorkspaces'
import styles from './WorkspacePage.module.css'

export default function WorkspacePage() {
  const { data: workspaces, isLoading, isError, error, refetch } = useWorkspaces()
  const createMutation = useCreateWorkspace()
  const updateMutation = useUpdateWorkspace()
  const deleteMutation = useDeleteWorkspace()

  // ── Create form state ──────────────────────────────────────────────────
  const [showCreate, setShowCreate] = useState(false)
  const [newId, setNewId] = useState('')
  const [newName, setNewName] = useState('')
  const [newDesc, setNewDesc] = useState('')

  // ── Edit state ─────────────────────────────────────────────────────────
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editName, setEditName] = useState('')
  const [editDesc, setEditDesc] = useState('')

  function handleCreate() {
    if (!newId.trim() || !newName.trim()) return
    createMutation.mutate(
      { workspace_id: newId.trim(), workspace_name: newName.trim(), description: newDesc.trim() || undefined },
      {
        onSuccess: () => {
          setShowCreate(false)
          setNewId('')
          setNewName('')
          setNewDesc('')
        },
      },
    )
  }

  function startEdit(ws: { workspace_id: string; workspace_name: string; description: string | null }) {
    setEditingId(ws.workspace_id)
    setEditName(ws.workspace_name)
    setEditDesc(ws.description ?? '')
  }

  function handleUpdate() {
    if (!editingId || !editName.trim()) return
    updateMutation.mutate(
      { id: editingId, payload: { workspace_name: editName.trim(), description: editDesc.trim() || undefined } },
      { onSuccess: () => setEditingId(null) },
    )
  }

  function handleDelete(id: string) {
    if (!confirm(`워크스페이스 '${id}'를 삭제하시겠습니까?`)) return
    deleteMutation.mutate(id)
  }

  if (isLoading) return <PageSpinner />
  if (isError) {
    return (
      <ErrorState
        message={error instanceof Error ? error.message : '워크스페이스를 불러오지 못했습니다.'}
        onRetry={() => void refetch()}
      />
    )
  }

  return (
    <div className={styles.page}>
      <div className={styles.pageHeader}>
        <div>
          <h1 className={styles.pageTitle}>워크스페이스</h1>
          <p className={styles.pageSubtitle}>
            워크스페이스는 고객사/브랜드별 AI 모델을 구분하기 위한 작업 공간입니다.
          </p>
        </div>
        <button
          className={styles.createBtn}
          onClick={() => setShowCreate((v) => !v)}
        >
          {showCreate ? '취소' : '+ 새 워크스페이스'}
        </button>
      </div>

      {/* Create form */}
      {showCreate && (
        <Card padding="md" className={styles.formCard}>
          <h3 className={styles.formTitle}>새 워크스페이스 만들기</h3>
          <div className={styles.formFields}>
            <div className={styles.field}>
              <label className={styles.fieldLabel}>워크스페이스 ID *</label>
              <input
                className={styles.input}
                placeholder="예: company_a_workspace"
                value={newId}
                onChange={(e) => setNewId(e.target.value)}
              />
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel}>이름 *</label>
              <input
                className={styles.input}
                placeholder="예: A치킨 본사 워크스페이스"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel}>설명</label>
              <input
                className={styles.input}
                placeholder="선택 사항"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
              />
            </div>
          </div>
          {createMutation.isError && (
            <p className={styles.errorMsg}>
              ⚠️ {createMutation.error instanceof Error ? createMutation.error.message : '생성 실패'}
            </p>
          )}
          <button
            className={styles.submitBtn}
            disabled={!newId.trim() || !newName.trim() || createMutation.isPending}
            onClick={handleCreate}
          >
            {createMutation.isPending ? <><Spinner size="sm" /> 생성 중…</> : '생성'}
          </button>
        </Card>
      )}

      {/* Workspace list */}
      {!workspaces || workspaces.length === 0 ? (
        <EmptyState
          title="워크스페이스가 없습니다"
          description="첫 번째 워크스페이스를 만들어보세요."
        />
      ) : (
        <div className={styles.list}>
          {workspaces.map((ws) => (
            <Card key={ws.workspace_id} padding="md" className={styles.wsCard}>
              {editingId === ws.workspace_id ? (
                /* Edit mode */
                <div className={styles.editForm}>
                  <input
                    className={styles.input}
                    value={editName}
                    onChange={(e) => setEditName(e.target.value)}
                    placeholder="이름"
                  />
                  <input
                    className={styles.input}
                    value={editDesc}
                    onChange={(e) => setEditDesc(e.target.value)}
                    placeholder="설명"
                  />
                  <div className={styles.editActions}>
                    <button className={styles.saveBtn} onClick={handleUpdate} disabled={updateMutation.isPending}>
                      {updateMutation.isPending ? '저장 중…' : '저장'}
                    </button>
                    <button className={styles.cancelBtn} onClick={() => setEditingId(null)}>취소</button>
                  </div>
                </div>
              ) : (
                /* View mode */
                <>
                  <div className={styles.wsHeader}>
                    <div>
                      <span className={styles.wsId}>{ws.workspace_id}</span>
                      <h3 className={styles.wsName}>{ws.workspace_name}</h3>
                      {ws.description && <p className={styles.wsDesc}>{ws.description}</p>}
                    </div>
                    <div className={styles.wsActions}>
                      <button className={styles.editBtn} onClick={() => startEdit(ws)}>수정</button>
                      <button className={styles.deleteBtn} onClick={() => handleDelete(ws.workspace_id)}>삭제</button>
                    </div>
                  </div>
                  <span className={styles.wsDate}>
                    생성: {new Date(ws.created_at).toLocaleDateString('ko-KR')}
                  </span>
                </>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
