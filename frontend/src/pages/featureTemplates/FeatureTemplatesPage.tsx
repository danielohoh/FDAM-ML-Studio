import { useState } from 'react'
import { Card } from '@/shared/ui/Card/Card'
import { EmptyState, ErrorState, Spinner } from '@/shared/ui/States'
import { getSelectedWorkspaceId } from '@/features/workspaces/ui/WorkspaceSwitcher'
import {
  useFeatureTemplates,
  useCreateFeatureTemplate,
  useUpdateFeatureTemplate,
  useDeleteFeatureTemplate,
  useFeatureItems,
  useCreateFeatureItem,
  useUpdateFeatureItem,
  useDeleteFeatureItem,
  useColumnMappings,
  useCreateColumnMapping,
  useUpdateColumnMapping,
  useDeleteColumnMapping,
  useAutoMapColumns,
} from '@/features/featureTemplates/hooks/useFeatureTemplates'
import type {
  FeatureTemplateResponse,
  FeatureTemplateItemResponse,
  FeatureColumnMappingResponse,
  AutoMapResponse,
} from '@/entities/featureTemplate/model/types'
import styles from './FeatureTemplatesPage.module.css'

// ── Constants ──────────────────────────────────────────────────────────────────

const TASK_OPTIONS = ['classification', 'regression', 'anomaly']
const SCOPE_OPTIONS = ['global', 'company', 'brand', 'industry']
const FEATURE_TYPE_OPTIONS = ['numeric', 'categorical', 'exclude', 'target']

// ── Template List Panel ────────────────────────────────────────────────────────

function TemplateListPanel({
  selectedId,
  onSelect,
}: {
  selectedId: string | null
  onSelect: (id: string | null) => void
}) {
  const { data: templates, isLoading, isError, error, refetch } = useFeatureTemplates()
  const createMutation = useCreateFeatureTemplate()

  const [showCreate, setShowCreate] = useState(false)
  const [newId, setNewId] = useState('')
  const [newName, setNewName] = useState('')
  const [newTask, setNewTask] = useState('classification')
  const [newTarget, setNewTarget] = useState('')
  const [newScope, setNewScope] = useState('global')
  const [newDesc, setNewDesc] = useState('')

  function handleCreate() {
    if (!newId.trim() || !newName.trim()) return
    createMutation.mutate(
      {
        template_id: newId.trim(),
        template_name: newName.trim(),
        task: newTask,
        target_column: newTask !== 'anomaly' && newTarget.trim() ? newTarget.trim() : undefined,
        scope_type: newScope,
        workspace_id: getSelectedWorkspaceId() || undefined,
        description: newDesc.trim() || undefined,
      },
      {
        onSuccess: (created) => {
          setShowCreate(false)
          setNewId('')
          setNewName('')
          setNewTask('classification')
          setNewTarget('')
          setNewScope('global')
          setNewDesc('')
          onSelect(created.template_id)
        },
      },
    )
  }

  if (isLoading) return <div className={styles.listPanel}><Spinner /></div>
  if (isError) return (
    <div className={styles.listPanel}>
      <ErrorState
        message={error instanceof Error ? error.message : '템플릿 목록 로딩 실패'}
        onRetry={() => void refetch()}
      />
    </div>
  )

  return (
    <div className={styles.listPanel}>
      <div className={styles.listHeader}>
        <h2 className={styles.listTitle}>📋 템플릿 목록</h2>
        <button className={styles.addBtn} onClick={() => setShowCreate((v) => !v)}>
          {showCreate ? '취소' : '+ 새 템플릿'}
        </button>
      </div>

      {showCreate && (
        <Card padding="sm" className={styles.miniForm}>
          <div className={styles.formCol}>
            <input
              className={styles.input}
              placeholder="템플릿 ID * (예: tmpl_sales_v1)"
              value={newId}
              onChange={(e) => setNewId(e.target.value)}
            />
            <input
              className={styles.input}
              placeholder="템플릿 이름 *"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
            />
            <div className={styles.formRow}>
              <select
                className={styles.select}
                value={newTask}
                onChange={(e) => setNewTask(e.target.value)}
              >
                {TASK_OPTIONS.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
              <select
                className={styles.select}
                value={newScope}
                onChange={(e) => setNewScope(e.target.value)}
              >
                {SCOPE_OPTIONS.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>
            {newTask !== 'anomaly' && (
              <input
                className={styles.input}
                placeholder="타깃 컬럼 (예: churn)"
                value={newTarget}
                onChange={(e) => setNewTarget(e.target.value)}
              />
            )}
            <input
              className={styles.input}
              placeholder="설명 (선택)"
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
            />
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
              {createMutation.isPending ? '생성 중…' : '생성'}
            </button>
          </div>
        </Card>
      )}

      {!templates || templates.length === 0 ? (
        <EmptyState
          title="등록된 변수 템플릿이 없습니다"
          description="+ 새 템플릿 버튼으로 첫 번째 템플릿을 만들어보세요."
        />
      ) : (
        <div className={styles.itemList}>
          {templates.map((tmpl) => (
            <div
              key={tmpl.template_id}
              className={`${styles.listRow} ${selectedId === tmpl.template_id ? styles.listRowActive : ''}`}
              onClick={() => onSelect(selectedId === tmpl.template_id ? null : tmpl.template_id)}
            >
              <div className={styles.listRowInfo}>
                <span className={styles.rowId}>{tmpl.template_id}</span>
                <span className={styles.rowName}>{tmpl.template_name}</span>
                <div className={styles.rowBadges}>
                  <span className={`${styles.badge} ${styles[`task_${tmpl.task}`]}`}>{tmpl.task}</span>
                  <span className={styles.badgeGray}>{tmpl.scope_type}</span>
                </div>
              </div>
              <span className={styles.rowChevron}>›</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Template Meta Card ─────────────────────────────────────────────────────────

function TemplateMetaCard({
  template,
  onDelete,
}: {
  template: FeatureTemplateResponse
  onDelete: () => void
}) {
  const updateMutation = useUpdateFeatureTemplate()
  const [editing, setEditing] = useState(false)
  const [editName, setEditName] = useState(template.template_name)
  const [editTask, setEditTask] = useState(template.task)
  const [editTarget, setEditTarget] = useState(template.target_column ?? '')
  const [editScope, setEditScope] = useState(template.scope_type)
  const [editDesc, setEditDesc] = useState(template.description ?? '')

  function handleUpdate() {
    updateMutation.mutate(
      {
        id: template.template_id,
        payload: {
          template_name: editName.trim() || undefined,
          task: editTask,
          target_column: editTask !== 'anomaly' && editTarget.trim() ? editTarget.trim() : undefined,
          scope_type: editScope,
          description: editDesc.trim() || undefined,
        },
      },
      { onSuccess: () => setEditing(false) },
    )
  }

  return (
    <Card padding="md" className={styles.metaCard}>
      {editing ? (
        <div className={styles.editForm}>
          <div className={styles.formRow}>
            <div className={styles.field}>
              <label className={styles.fieldLabel}>템플릿 이름</label>
              <input className={styles.input} value={editName} onChange={(e) => setEditName(e.target.value)} />
            </div>
          </div>
          <div className={styles.formRow}>
            <div className={styles.field}>
              <label className={styles.fieldLabel}>작업 유형</label>
              <select className={styles.select} value={editTask} onChange={(e) => setEditTask(e.target.value)}>
                {TASK_OPTIONS.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel}>범위</label>
              <select className={styles.select} value={editScope} onChange={(e) => setEditScope(e.target.value)}>
                {SCOPE_OPTIONS.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
          </div>
          {editTask !== 'anomaly' && (
            <div className={styles.field}>
              <label className={styles.fieldLabel}>타깃 컬럼</label>
              <input className={styles.input} value={editTarget} onChange={(e) => setEditTarget(e.target.value)} placeholder="예: churn" />
            </div>
          )}
          <div className={styles.field}>
            <label className={styles.fieldLabel}>설명</label>
            <input className={styles.input} value={editDesc} onChange={(e) => setEditDesc(e.target.value)} placeholder="선택 사항" />
          </div>
          {updateMutation.isError && (
            <p className={styles.errorMsg}>
              ⚠️ {updateMutation.error instanceof Error ? updateMutation.error.message : '수정 실패'}
            </p>
          )}
          <div className={styles.editActions}>
            <button className={styles.saveBtn} onClick={handleUpdate} disabled={updateMutation.isPending}>
              {updateMutation.isPending ? '저장 중…' : '저장'}
            </button>
            <button className={styles.cancelBtn} onClick={() => setEditing(false)}>취소</button>
          </div>
        </div>
      ) : (
        <>
          <div className={styles.metaHeader}>
            <div>
              <span className={styles.rowId}>{template.template_id}</span>
              <h3 className={styles.metaName}>{template.template_name}</h3>
              {template.description && <p className={styles.metaDesc}>{template.description}</p>}
            </div>
            <div className={styles.metaActions}>
              <button className={styles.editBtnSm} onClick={() => setEditing(true)}>수정</button>
              <button className={styles.deleteBtnSm} onClick={onDelete}>삭제</button>
            </div>
          </div>
          <div className={styles.metaFields}>
            <MetaField label="작업" value={template.task} />
            <MetaField label="범위" value={template.scope_type} />
            <MetaField label="타깃 컬럼" value={template.target_column ?? '—'} />
            {template.model_type_code && <MetaField label="모델 타입" value={template.model_type_code} />}
            {template.company_id && <MetaField label="고객사" value={template.company_id} />}
            {template.brand_id && <MetaField label="브랜드" value={template.brand_id} />}
          </div>
          <span className={styles.metaDate}>
            생성: {new Date(template.created_at).toLocaleDateString('ko-KR')}
          </span>
        </>
      )}
    </Card>
  )
}

function MetaField({ label, value }: { label: string; value: string }) {
  return (
    <div className={styles.metaFieldItem}>
      <span className={styles.metaFieldLabel}>{label}</span>
      <span className={styles.metaFieldValue}>{value}</span>
    </div>
  )
}

// ── Items Tab ──────────────────────────────────────────────────────────────────

function ItemsTab({ templateId }: { templateId: string }) {
  const { data: items, isLoading } = useFeatureItems(templateId)
  const createMutation = useCreateFeatureItem(templateId)
  const updateMutation = useUpdateFeatureItem(templateId)
  const deleteMutation = useDeleteFeatureItem(templateId)

  const [showCreate, setShowCreate] = useState(false)
  const [newName, setNewName] = useState('')
  const [newGroup, setNewGroup] = useState('')
  const [newType, setNewType] = useState('')
  const [newRequired, setNewRequired] = useState(false)
  const [newDefault, setNewDefault] = useState('')
  const [newSort, setNewSort] = useState(0)
  const [newDesc, setNewDesc] = useState('')

  const [editingId, setEditingId] = useState<number | null>(null)
  const [editName, setEditName] = useState('')
  const [editGroup, setEditGroup] = useState('')
  const [editType, setEditType] = useState('')
  const [editRequired, setEditRequired] = useState(false)
  const [editDefault, setEditDefault] = useState('')
  const [editSort, setEditSort] = useState(0)
  const [editDesc, setEditDesc] = useState('')

  function handleCreate() {
    if (!newName.trim()) return
    createMutation.mutate(
      {
        feature_name: newName.trim(),
        feature_group: newGroup.trim() || undefined,
        feature_type: newType || undefined,
        required_yn: newRequired,
        default_value: newDefault.trim() || undefined,
        description: newDesc.trim() || undefined,
        sort_order: newSort,
      },
      {
        onSuccess: () => {
          setShowCreate(false)
          setNewName('')
          setNewGroup('')
          setNewType('')
          setNewRequired(false)
          setNewDefault('')
          setNewSort(0)
          setNewDesc('')
        },
      },
    )
  }

  function startEditItem(item: FeatureTemplateItemResponse) {
    setEditingId(item.id)
    setEditName(item.feature_name)
    setEditGroup(item.feature_group ?? '')
    setEditType(item.feature_type ?? '')
    setEditRequired(item.required_yn)
    setEditDefault(item.default_value ?? '')
    setEditSort(item.sort_order)
    setEditDesc(item.description ?? '')
  }

  function handleUpdate() {
    if (!editingId || !editName.trim()) return
    updateMutation.mutate(
      {
        itemId: editingId,
        payload: {
          feature_name: editName.trim(),
          feature_group: editGroup.trim() || undefined,
          feature_type: editType || undefined,
          required_yn: editRequired,
          default_value: editDefault.trim() || undefined,
          description: editDesc.trim() || undefined,
          sort_order: editSort,
        },
      },
      { onSuccess: () => setEditingId(null) },
    )
  }

  function handleDelete(itemId: number, name: string) {
    if (!confirm(`변수 항목 '${name}'을 삭제하시겠습니까?`)) return
    deleteMutation.mutate(itemId)
  }

  return (
    <div className={styles.tabContent}>
      <div className={styles.tabSectionHeader}>
        <span className={styles.tabSectionTitle}>변수 항목</span>
        <button className={styles.addBtn} onClick={() => setShowCreate((v) => !v)}>
          {showCreate ? '취소' : '+ 변수 추가'}
        </button>
      </div>

      {showCreate && (
        <Card padding="sm" className={styles.miniForm}>
          <div className={styles.formCol}>
            <div className={styles.formRow}>
              <input
                className={styles.input}
                placeholder="변수명 * (예: sales_30d)"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
              <input
                className={styles.input}
                placeholder="그룹 (예: sales)"
                value={newGroup}
                onChange={(e) => setNewGroup(e.target.value)}
              />
            </div>
            <div className={styles.formRow}>
              <select className={styles.select} value={newType} onChange={(e) => setNewType(e.target.value)}>
                <option value="">유형 선택</option>
                {FEATURE_TYPE_OPTIONS.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
              <input
                className={styles.inputSm}
                type="number"
                placeholder="정렬 순서"
                value={newSort}
                onChange={(e) => setNewSort(Number(e.target.value))}
              />
              <label className={styles.checkLabel}>
                <input type="checkbox" checked={newRequired} onChange={(e) => setNewRequired(e.target.checked)} />
                필수
              </label>
            </div>
            <div className={styles.formRow}>
              <input
                className={styles.input}
                placeholder="기본값 (선택)"
                value={newDefault}
                onChange={(e) => setNewDefault(e.target.value)}
              />
              <input
                className={styles.input}
                placeholder="설명 (선택)"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
              />
            </div>
            {createMutation.isError && (
              <p className={styles.errorMsg}>
                ⚠️ {createMutation.error instanceof Error ? createMutation.error.message : '생성 실패'}
              </p>
            )}
            <button
              className={styles.submitBtn}
              disabled={!newName.trim() || createMutation.isPending}
              onClick={handleCreate}
            >
              {createMutation.isPending ? '추가 중…' : '추가'}
            </button>
          </div>
        </Card>
      )}

      {isLoading ? (
        <Spinner />
      ) : !items || items.length === 0 ? (
        <EmptyState title="등록된 변수 항목이 없습니다" description="변수를 추가해 이 템플릿의 입력 변수를 정의하세요." />
      ) : (
        <div className={styles.itemList}>
          {items.map((item) => (
            <div key={item.id} className={styles.itemRow}>
              {editingId === item.id ? (
                <div className={styles.inlineEdit} onClick={(e) => e.stopPropagation()}>
                  <input className={styles.inputSm} value={editName} onChange={(e) => setEditName(e.target.value)} placeholder="변수명" />
                  <input className={styles.inputSm} value={editGroup} onChange={(e) => setEditGroup(e.target.value)} placeholder="그룹" />
                  <select className={styles.selectSm} value={editType} onChange={(e) => setEditType(e.target.value)}>
                    <option value="">유형</option>
                    {FEATURE_TYPE_OPTIONS.map((t) => <option key={t} value={t}>{t}</option>)}
                  </select>
                  <input className={styles.inputSm} type="number" value={editSort} onChange={(e) => setEditSort(Number(e.target.value))} placeholder="순서" style={{ width: 60 }} />
                  <label className={styles.checkLabel}>
                    <input type="checkbox" checked={editRequired} onChange={(e) => setEditRequired(e.target.checked)} />
                    필수
                  </label>
                  <input className={styles.inputSm} value={editDefault} onChange={(e) => setEditDefault(e.target.value)} placeholder="기본값" />
                  <input className={styles.inputSm} value={editDesc} onChange={(e) => setEditDesc(e.target.value)} placeholder="설명" />
                  <button className={styles.saveBtnSm} onClick={handleUpdate} disabled={updateMutation.isPending}>저장</button>
                  <button className={styles.cancelBtnSm} onClick={() => setEditingId(null)}>취소</button>
                </div>
              ) : (
                <>
                  <div className={styles.itemInfo}>
                    {item.required_yn && <span className={styles.requiredStar} title="필수 변수">*</span>}
                    <span className={styles.itemId}>{String(item.sort_order).padStart(2, '0')}</span>
                    <span className={styles.itemName}>{item.feature_name}</span>
                    {item.feature_group && <span className={styles.itemTag}>{item.feature_group}</span>}
                    {item.feature_type && (
                      <span className={`${styles.typeChip} ${styles[`type_${item.feature_type}`]}`}>
                        {item.feature_type}
                      </span>
                    )}
                    {item.description && <span className={styles.itemDesc}>{item.description}</span>}
                  </div>
                  <div className={styles.rowActions}>
                    <button className={styles.editBtnSm} onClick={() => startEditItem(item)}>수정</button>
                    <button className={styles.deleteBtnSm} onClick={() => handleDelete(item.id, item.feature_name)}>삭제</button>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Mappings Tab ───────────────────────────────────────────────────────────────

function MappingsTab({
  templateId,
  featureNames,
}: {
  templateId: string
  featureNames: string[]
}) {
  const { data: mappings, isLoading } = useColumnMappings(templateId)
  const createMutation = useCreateColumnMapping(templateId)
  const updateMutation = useUpdateColumnMapping(templateId)
  const deleteMutation = useDeleteColumnMapping(templateId)
  const autoMapMutation = useAutoMapColumns(templateId)

  const [showCreate, setShowCreate] = useState(false)
  const [newStandard, setNewStandard] = useState('')
  const [newSource, setNewSource] = useState('')
  const [newDataset, setNewDataset] = useState('')

  const [editingId, setEditingId] = useState<number | null>(null)
  const [editSource, setEditSource] = useState('')
  const [editDataset, setEditDataset] = useState('')

  // Auto-map state
  const [autoColumns, setAutoColumns] = useState('')
  const [autoDatasetId, setAutoDatasetId] = useState('')
  const [autoOverwrite, setAutoOverwrite] = useState(false)
  const [autoResult, setAutoResult] = useState<AutoMapResponse | null>(null)

  function handleCreate() {
    if (!newStandard.trim() || !newSource.trim()) return
    createMutation.mutate(
      {
        standard_feature_name: newStandard.trim(),
        source_column_name: newSource.trim(),
        dataset_id: newDataset.trim() || undefined,
      },
      {
        onSuccess: () => {
          setShowCreate(false)
          setNewStandard('')
          setNewSource('')
          setNewDataset('')
        },
      },
    )
  }

  function handleUpdate() {
    if (!editingId) return
    updateMutation.mutate(
      {
        mappingId: editingId,
        payload: {
          source_column_name: editSource.trim() || undefined,
          dataset_id: editDataset.trim() || undefined,
        },
      },
      { onSuccess: () => setEditingId(null) },
    )
  }

  function handleDelete(mappingId: number, name: string) {
    if (!confirm(`컬럼 매핑 '${name}'을 삭제하시겠습니까?`)) return
    deleteMutation.mutate(mappingId)
  }

  function handleAutoMap() {
    const cols = autoColumns
      .split(/[\n,]/)
      .map((c) => c.trim())
      .filter(Boolean)
    if (cols.length === 0) return
    autoMapMutation.mutate(
      {
        dataset_columns: cols,
        dataset_id: autoDatasetId.trim() || undefined,
        overwrite: autoOverwrite,
      },
      { onSuccess: (result) => setAutoResult(result) },
    )
  }

  function startEditMapping(mapping: FeatureColumnMappingResponse) {
    setEditingId(mapping.id)
    setEditSource(mapping.source_column_name)
    setEditDataset(mapping.dataset_id ?? '')
  }

  return (
    <div className={styles.tabContent}>
      <p className={styles.sectionHint}>
        컬럼 매핑은 업로드한 CSV 컬럼명과 표준 변수명을 연결하는 기능입니다.
      </p>

      {/* Auto-map section */}
      <Card padding="md" className={styles.autoMapCard}>
        <div className={styles.autoMapHeader}>
          <span className={styles.autoMapTitle}>🪄 자동 매핑</span>
          <span className={styles.autoMapDesc}>CSV 컬럼명을 입력하면 템플릿 변수와 자동으로 연결합니다.</span>
        </div>
        <div className={styles.autoMapBody}>
          <div className={styles.field}>
            <label className={styles.fieldLabel}>CSV 컬럼 목록 * (콤마 또는 줄바꿈 구분)</label>
            <textarea
              className={styles.textarea}
              rows={3}
              placeholder="예: sales_30d, qscv_score, store_id"
              value={autoColumns}
              onChange={(e) => setAutoColumns(e.target.value)}
            />
          </div>
          <div className={styles.formRow}>
            <div className={styles.field}>
              <label className={styles.fieldLabel}>Dataset ID (선택)</label>
              <input
                className={styles.input}
                placeholder="예: ds_20260606_0001"
                value={autoDatasetId}
                onChange={(e) => setAutoDatasetId(e.target.value)}
              />
            </div>
            <label className={styles.checkLabel} style={{ marginTop: 22 }}>
              <input
                type="checkbox"
                checked={autoOverwrite}
                onChange={(e) => setAutoOverwrite(e.target.checked)}
              />
              기존 매핑 덮어쓰기
            </label>
          </div>
          {autoMapMutation.isError && (
            <p className={styles.errorMsg}>
              ⚠️ {autoMapMutation.error instanceof Error ? autoMapMutation.error.message : '자동 매핑 실패'}
            </p>
          )}
          <button
            className={styles.autoMapBtn}
            disabled={!autoColumns.trim() || autoMapMutation.isPending}
            onClick={handleAutoMap}
          >
            {autoMapMutation.isPending ? '매핑 중…' : '🪄 자동 매핑 실행'}
          </button>

          {autoResult && (
            <div className={styles.autoMapResult}>
              <p className={styles.autoMapResultTitle}>
                ✅ {autoResult.mappings_created}개 매핑 생성됨
              </p>
              {autoResult.mapped.length > 0 && (
                <div className={styles.autoMapGroup}>
                  <span className={styles.autoMapGroupLabel}>매핑 성공</span>
                  {autoResult.mapped.map((m) => (
                    <div key={m.standard_feature_name} className={styles.autoMapRow}>
                      <span className={styles.autoMapFeature}>{m.standard_feature_name}</span>
                      <span className={styles.autoMapArrow}>→</span>
                      <span className={styles.autoMapSource}>{m.source_column_name}</span>
                      <span className={styles.matchChip}>{m.match_method}</span>
                    </div>
                  ))}
                </div>
              )}
              {autoResult.unmapped_required.length > 0 && (
                <div className={styles.autoMapGroup}>
                  <span className={styles.autoMapGroupLabelWarn}>⚠️ 필수 변수 미매핑</span>
                  {autoResult.unmapped_required.map((f) => (
                    <div key={f} className={styles.autoMapRowWarn}>{f}</div>
                  ))}
                </div>
              )}
              {autoResult.warnings.length > 0 && (
                <div className={styles.autoMapWarnings}>
                  {autoResult.warnings.map((w, i) => (
                    <p key={i} className={styles.warningMsg}>{w}</p>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </Card>

      {/* Manual mapping management */}
      <div className={styles.tabSectionHeader}>
        <span className={styles.tabSectionTitle}>매핑 목록</span>
        <button className={styles.addBtn} onClick={() => setShowCreate((v) => !v)}>
          {showCreate ? '취소' : '+ 매핑 추가'}
        </button>
      </div>

      {showCreate && (
        <Card padding="sm" className={styles.miniForm}>
          <div className={styles.formCol}>
            <div className={styles.formRow}>
              <div className={styles.field} style={{ flex: 1 }}>
                <label className={styles.fieldLabel}>표준 변수명 *</label>
                {featureNames.length > 0 ? (
                  <select className={styles.select} value={newStandard} onChange={(e) => setNewStandard(e.target.value)}>
                    <option value="">선택…</option>
                    {featureNames.map((f) => <option key={f} value={f}>{f}</option>)}
                  </select>
                ) : (
                  <input
                    className={styles.input}
                    placeholder="표준 변수명 *"
                    value={newStandard}
                    onChange={(e) => setNewStandard(e.target.value)}
                  />
                )}
              </div>
              <div className={styles.field} style={{ flex: 1 }}>
                <label className={styles.fieldLabel}>CSV 컬럼명 *</label>
                <input
                  className={styles.input}
                  placeholder="예: monthly_revenue_30d"
                  value={newSource}
                  onChange={(e) => setNewSource(e.target.value)}
                />
              </div>
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel}>Dataset ID (선택 — 비우면 전체 적용)</label>
              <input
                className={styles.input}
                placeholder="예: ds_20260606_0001"
                value={newDataset}
                onChange={(e) => setNewDataset(e.target.value)}
              />
            </div>
            {createMutation.isError && (
              <p className={styles.errorMsg}>
                ⚠️ {createMutation.error instanceof Error ? createMutation.error.message : '생성 실패'}
              </p>
            )}
            <button
              className={styles.submitBtn}
              disabled={!newStandard.trim() || !newSource.trim() || createMutation.isPending}
              onClick={handleCreate}
            >
              {createMutation.isPending ? '추가 중…' : '추가'}
            </button>
          </div>
        </Card>
      )}

      {isLoading ? (
        <Spinner />
      ) : !mappings || mappings.length === 0 ? (
        <EmptyState title="등록된 컬럼 매핑이 없습니다" description="자동 매핑 또는 수동 추가로 컬럼을 연결해보세요." />
      ) : (
        <div className={styles.itemList}>
          {mappings.map((mapping) => (
            <div key={mapping.id} className={styles.itemRow}>
              {editingId === mapping.id ? (
                <div className={styles.inlineEdit}>
                  <input
                    className={styles.inputSm}
                    value={editSource}
                    onChange={(e) => setEditSource(e.target.value)}
                    placeholder="CSV 컬럼명"
                  />
                  <input
                    className={styles.inputSm}
                    value={editDataset}
                    onChange={(e) => setEditDataset(e.target.value)}
                    placeholder="Dataset ID (선택)"
                  />
                  <button className={styles.saveBtnSm} onClick={handleUpdate} disabled={updateMutation.isPending}>저장</button>
                  <button className={styles.cancelBtnSm} onClick={() => setEditingId(null)}>취소</button>
                </div>
              ) : (
                <>
                  <div className={styles.itemInfo}>
                    <span className={styles.itemName}>{mapping.standard_feature_name}</span>
                    <span className={styles.autoMapArrow}>→</span>
                    <span className={styles.itemId}>{mapping.source_column_name}</span>
                    {mapping.dataset_id && <span className={styles.itemTag}>{mapping.dataset_id}</span>}
                  </div>
                  <div className={styles.rowActions}>
                    <button className={styles.editBtnSm} onClick={() => startEditMapping(mapping)}>수정</button>
                    <button className={styles.deleteBtnSm} onClick={() => handleDelete(mapping.id, mapping.standard_feature_name)}>삭제</button>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Template Detail Panel ──────────────────────────────────────────────────────

type TabId = 'items' | 'mappings'

function TemplateDetailPanel({
  templateId,
  onDeleted,
}: {
  templateId: string
  onDeleted: () => void
}) {
  const { data: template, isLoading, isError, error } = useFeatureTemplates()
  const deleteMutation = useDeleteFeatureTemplate()
  const { data: items } = useFeatureItems(templateId)
  const [activeTab, setActiveTab] = useState<TabId>('items')

  const tmpl = template?.find((t) => t.template_id === templateId)
  const featureNames = (items ?? []).map((i) => i.feature_name)

  if (isLoading) return <div className={styles.detailPanel}><Spinner /></div>
  if (isError) return (
    <div className={styles.detailPanel}>
      <ErrorState message={error instanceof Error ? error.message : '템플릿 로딩 실패'} />
    </div>
  )
  if (!tmpl) return (
    <div className={styles.detailPanel}>
      <EmptyState title="템플릿을 찾을 수 없습니다" description="목록에서 다시 선택해주세요." />
    </div>
  )

  function handleDelete() {
    if (!confirm(`템플릿 '${tmpl!.template_id}'을 삭제하시겠습니까? 모든 변수 항목과 컬럼 매핑도 함께 삭제됩니다.`)) return
    deleteMutation.mutate(tmpl!.template_id, { onSuccess: onDeleted })
  }

  return (
    <div className={styles.detailPanel}>
      <TemplateMetaCard template={tmpl} onDelete={handleDelete} />

      {/* Tabs */}
      <div className={styles.tabs}>
        <button
          className={`${styles.tab} ${activeTab === 'items' ? styles.tabActive : ''}`}
          onClick={() => setActiveTab('items')}
        >
          📋 변수 항목
        </button>
        <button
          className={`${styles.tab} ${activeTab === 'mappings' ? styles.tabActive : ''}`}
          onClick={() => setActiveTab('mappings')}
        >
          🔗 컬럼 매핑
        </button>
      </div>

      <div className={styles.tabPanel}>
        {activeTab === 'items' && <ItemsTab templateId={templateId} />}
        {activeTab === 'mappings' && (
          <MappingsTab templateId={templateId} featureNames={featureNames} />
        )}
      </div>
    </div>
  )
}

// ── Main Page ──────────────────────────────────────────────────────────────────

export default function FeatureTemplatesPage() {
  const [selectedTemplateId, setSelectedTemplateId] = useState<string | null>(null)

  function handleDeleted() {
    setSelectedTemplateId(null)
  }

  return (
    <div className={styles.page}>
      <div className={styles.pageHeader}>
        <h1 className={styles.pageTitle}>변수 템플릿</h1>
        <p className={styles.pageSubtitle}>
          변수 템플릿은 모델 학습에 사용할 입력 변수와 타깃 컬럼을 미리 정의하는 기능입니다.
          템플릿을 만들고 변수 항목을 추가한 뒤, 컬럼 매핑으로 CSV 컬럼과 연결하세요.
        </p>
      </div>

      <div className={styles.layout}>
        <TemplateListPanel
          selectedId={selectedTemplateId}
          onSelect={setSelectedTemplateId}
        />

        {selectedTemplateId ? (
          <TemplateDetailPanel
            templateId={selectedTemplateId}
            onDeleted={handleDeleted}
          />
        ) : (
          <div className={styles.detailPanel}>
            <EmptyState
              title="템플릿을 선택해주세요"
              description="왼쪽 목록에서 변수 템플릿을 클릭하면 상세 정보와 변수 항목을 관리할 수 있습니다."
            />
          </div>
        )}
      </div>
    </div>
  )
}
