import { useState } from 'react'
import { Card } from '@/shared/ui/Card/Card'
import { EmptyState, ErrorState, Spinner } from '@/shared/ui/States'
import { useCompanies, useCreateCompany, useUpdateCompany } from '@/features/companies/hooks/useCompanies'
import { useBrandsByCompany, useCreateBrand, useUpdateBrand } from '@/features/brands/hooks/useBrands'
import { useModelTypes, useCreateModelType } from '@/features/modelTypes/hooks/useModelTypes'
import styles from './CompaniesPage.module.css'

// ── Company Section ──────────────────────────────────────────────────────────

function CompanySection({
  selectedCompanyId,
  onSelectCompany,
}: {
  selectedCompanyId: string | null
  onSelectCompany: (id: string | null) => void
}) {
  const { data: companies, isLoading, isError, error, refetch } = useCompanies()
  const createMutation = useCreateCompany()
  const updateMutation = useUpdateCompany()

  const [showCreate, setShowCreate] = useState(false)
  const [newId, setNewId] = useState('')
  const [newName, setNewName] = useState('')
  const [newType, setNewType] = useState('')

  const [editingId, setEditingId] = useState<string | null>(null)
  const [editName, setEditName] = useState('')
  const [editType, setEditType] = useState('')

  function handleCreate() {
    if (!newId.trim() || !newName.trim()) return
    createMutation.mutate(
      { company_id: newId.trim(), company_name: newName.trim(), business_type: newType.trim() || undefined },
      { onSuccess: () => { setShowCreate(false); setNewId(''); setNewName(''); setNewType('') } },
    )
  }

  if (isLoading) return <Spinner />
  if (isError) return <ErrorState message={error instanceof Error ? error.message : '고객사 목록 로딩 실패'} onRetry={() => void refetch()} />

  return (
    <div className={styles.section}>
      <div className={styles.sectionHeader}>
        <h2 className={styles.sectionTitle}>고객사</h2>
        <button className={styles.addBtn} onClick={() => setShowCreate((v) => !v)}>
          {showCreate ? '취소' : '+ 새 고객사'}
        </button>
      </div>

      {showCreate && (
        <Card padding="sm" className={styles.miniForm}>
          <div className={styles.formRow}>
            <input className={styles.input} placeholder="고객사 ID *" value={newId} onChange={(e) => setNewId(e.target.value)} />
            <input className={styles.input} placeholder="고객사명 *" value={newName} onChange={(e) => setNewName(e.target.value)} />
            <input className={styles.input} placeholder="업종 (선택)" value={newType} onChange={(e) => setNewType(e.target.value)} />
            <button className={styles.miniSubmit} disabled={!newId.trim() || !newName.trim() || createMutation.isPending} onClick={handleCreate}>
              {createMutation.isPending ? '…' : '생성'}
            </button>
          </div>
          {createMutation.isError && <p className={styles.errorMsg}>⚠️ {createMutation.error instanceof Error ? createMutation.error.message : '생성 실패'}</p>}
        </Card>
      )}

      {!companies || companies.length === 0 ? (
        <EmptyState title="등록된 고객사가 없습니다" description="첫 번째 고객사를 추가해보세요." />
      ) : (
        <div className={styles.itemList}>
          {companies.map((co) => (
            <div
              key={co.company_id}
              className={`${styles.itemRow} ${selectedCompanyId === co.company_id ? styles.itemRowActive : ''}`}
              onClick={() => onSelectCompany(selectedCompanyId === co.company_id ? null : co.company_id)}
            >
              {editingId === co.company_id ? (
                <div className={styles.inlineEdit} onClick={(e) => e.stopPropagation()}>
                  <input className={styles.inputSm} value={editName} onChange={(e) => setEditName(e.target.value)} />
                  <input className={styles.inputSm} value={editType} onChange={(e) => setEditType(e.target.value)} placeholder="업종" />
                  <button className={styles.saveBtnSm} onClick={() => {
                    updateMutation.mutate({ id: co.company_id, payload: { company_name: editName, business_type: editType || undefined } }, { onSuccess: () => setEditingId(null) })
                  }}>저장</button>
                  <button className={styles.cancelBtnSm} onClick={() => setEditingId(null)}>취소</button>
                </div>
              ) : (
                <>
                  <div className={styles.itemInfo}>
                    <span className={styles.itemId}>{co.company_id}</span>
                    <span className={styles.itemName}>{co.company_name}</span>
                    {co.business_type && <span className={styles.itemTag}>{co.business_type}</span>}
                  </div>
                  <button className={styles.editBtnSm} onClick={(e) => { e.stopPropagation(); setEditingId(co.company_id); setEditName(co.company_name); setEditType(co.business_type ?? '') }}>수정</button>
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Brand Section ────────────────────────────────────────────────────────────

function BrandSection({ companyId }: { companyId: string }) {
  const { data: brands, isLoading } = useBrandsByCompany(companyId)
  const createMutation = useCreateBrand()
  const updateMutation = useUpdateBrand()

  const [showCreate, setShowCreate] = useState(false)
  const [newId, setNewId] = useState('')
  const [newName, setNewName] = useState('')
  const [newIndustry, setNewIndustry] = useState('')

  const [editingId, setEditingId] = useState<string | null>(null)
  const [editName, setEditName] = useState('')
  const [editIndustry, setEditIndustry] = useState('')

  function handleCreate() {
    if (!newId.trim() || !newName.trim()) return
    createMutation.mutate(
      { companyId, payload: { brand_id: newId.trim(), brand_name: newName.trim(), industry_type: newIndustry.trim() || undefined } },
      { onSuccess: () => { setShowCreate(false); setNewId(''); setNewName(''); setNewIndustry('') } },
    )
  }

  return (
    <div className={styles.section}>
      <div className={styles.sectionHeader}>
        <h2 className={styles.sectionTitle}>🏷️ {companyId}의 브랜드</h2>
        <button className={styles.addBtn} onClick={() => setShowCreate((v) => !v)}>
          {showCreate ? '취소' : '+ 새 브랜드'}
        </button>
      </div>
      <p className={styles.hint}>브랜드는 고객사 하위 개념입니다. 프랜차이즈 브랜드를 등록하세요.</p>

      {showCreate && (
        <Card padding="sm" className={styles.miniForm}>
          <div className={styles.formRow}>
            <input className={styles.input} placeholder="브랜드 ID *" value={newId} onChange={(e) => setNewId(e.target.value)} />
            <input className={styles.input} placeholder="브랜드명 *" value={newName} onChange={(e) => setNewName(e.target.value)} />
            <input className={styles.input} placeholder="업종 (선택)" value={newIndustry} onChange={(e) => setNewIndustry(e.target.value)} />
            <button className={styles.miniSubmit} disabled={!newId.trim() || !newName.trim() || createMutation.isPending} onClick={handleCreate}>
              {createMutation.isPending ? '…' : '생성'}
            </button>
          </div>
          {createMutation.isError && <p className={styles.errorMsg}>⚠️ {createMutation.error instanceof Error ? createMutation.error.message : '생성 실패'}</p>}
        </Card>
      )}

      {isLoading ? (
        <Spinner />
      ) : !brands || brands.length === 0 ? (
        <EmptyState title="등록된 브랜드가 없습니다" description="이 고객사에 브랜드를 추가해보세요." />
      ) : (
        <div className={styles.itemList}>
          {brands.map((br) => (
            <div key={br.brand_id} className={styles.itemRow}>
              {editingId === br.brand_id ? (
                <div className={styles.inlineEdit}>
                  <input className={styles.inputSm} value={editName} onChange={(e) => setEditName(e.target.value)} />
                  <input className={styles.inputSm} value={editIndustry} onChange={(e) => setEditIndustry(e.target.value)} placeholder="업종" />
                  <button className={styles.saveBtnSm} onClick={() => {
                    updateMutation.mutate({ brandId: br.brand_id, payload: { brand_name: editName, industry_type: editIndustry || undefined } }, { onSuccess: () => setEditingId(null) })
                  }}>저장</button>
                  <button className={styles.cancelBtnSm} onClick={() => setEditingId(null)}>취소</button>
                </div>
              ) : (
                <>
                  <div className={styles.itemInfo}>
                    <span className={styles.itemId}>{br.brand_id}</span>
                    <span className={styles.itemName}>{br.brand_name}</span>
                    {br.industry_type && <span className={styles.itemTag}>{br.industry_type}</span>}
                  </div>
                  <button className={styles.editBtnSm} onClick={() => { setEditingId(br.brand_id); setEditName(br.brand_name); setEditIndustry(br.industry_type ?? '') }}>수정</button>
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── ModelType Section ────────────────────────────────────────────────────────

function ModelTypeSection() {
  const { data: modelTypes, isLoading } = useModelTypes()
  const createMutation = useCreateModelType()

  const [showCreate, setShowCreate] = useState(false)
  const [newCode, setNewCode] = useState('')
  const [newName, setNewName] = useState('')

  function handleCreate() {
    if (!newCode.trim() || !newName.trim()) return
    createMutation.mutate(
      { model_type_code: newCode.trim(), model_type_name: newName.trim() },
      { onSuccess: () => { setShowCreate(false); setNewCode(''); setNewName('') } },
    )
  }

  return (
    <div className={styles.section}>
      <div className={styles.sectionHeader}>
        <h2 className={styles.sectionTitle}>📊 모델 타입</h2>
        <button className={styles.addBtn} onClick={() => setShowCreate((v) => !v)}>
          {showCreate ? '취소' : '+ 추가'}
        </button>
      </div>

      {showCreate && (
        <Card padding="sm" className={styles.miniForm}>
          <div className={styles.formRow}>
            <input className={styles.input} placeholder="코드 (snake_case) *" value={newCode} onChange={(e) => setNewCode(e.target.value)} />
            <input className={styles.input} placeholder="이름 *" value={newName} onChange={(e) => setNewName(e.target.value)} />
            <button className={styles.miniSubmit} disabled={!newCode.trim() || !newName.trim() || createMutation.isPending} onClick={handleCreate}>
              {createMutation.isPending ? '…' : '생성'}
            </button>
          </div>
          {createMutation.isError && <p className={styles.errorMsg}>⚠️ {createMutation.error instanceof Error ? createMutation.error.message : '생성 실패'}</p>}
        </Card>
      )}

      {isLoading ? (
        <Spinner />
      ) : !modelTypes || modelTypes.length === 0 ? (
        <EmptyState title="모델 타입이 없습니다" />
      ) : (
        <div className={styles.itemList}>
          {modelTypes.map((mt) => (
            <div key={mt.model_type_code} className={styles.itemRow}>
              <div className={styles.itemInfo}>
                <span className={styles.itemId}>{mt.model_type_code}</span>
                <span className={styles.itemName}>{mt.model_type_name}</span>
                {mt.description && <span className={styles.itemDesc}>{mt.description}</span>}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Main Page ────────────────────────────────────────────────────────────────

export default function CompaniesPage() {
  const [selectedCompanyId, setSelectedCompanyId] = useState<string | null>(null)

  return (
    <div className={styles.page}>
      <div className={styles.pageHeader}>
        <h1 className={styles.pageTitle}>고객사 / 브랜드</h1>
        <p className={styles.pageSubtitle}>
          프랜차이즈 본사와 브랜드를 관리합니다. 고객사를 선택하면 하위 브랜드를 확인할 수 있습니다.
        </p>
      </div>

      <div className={styles.layout}>
        <div className={styles.mainCol}>
          <CompanySection
            selectedCompanyId={selectedCompanyId}
            onSelectCompany={setSelectedCompanyId}
          />
          {selectedCompanyId && <BrandSection companyId={selectedCompanyId} />}
        </div>
        <div className={styles.sideCol}>
          <ModelTypeSection />
        </div>
      </div>
    </div>
  )
}
