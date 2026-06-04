import { useState } from 'react'
import { ModelVersionSelector } from '@/features/predictions/ui/ModelVersionSelector'
import { SinglePredictForm } from '@/features/predictions/ui/SinglePredictForm'
import { BatchPredictForm } from '@/features/predictions/ui/BatchPredictForm'
import { Card } from '@/shared/ui/Card/Card'
import styles from './PredictionsPage.module.css'

type Tab = 'single' | 'batch'

export default function PredictionsPage() {
  const [activeTab, setActiveTab] = useState<Tab>('single')
  const [selectedModel, setSelectedModel] = useState('')
  const [selectedVersion, setSelectedVersion] = useState('') // "" = production auto

  return (
    <div className={styles.page}>
      {/* Page header */}
      <div className={styles.pageHeader}>
        <div>
          <h1 className={styles.pageTitle}>예측 테스트</h1>
          <p className={styles.pageSubtitle}>
            등록된 모델로 단건 예측 또는 CSV 배치 예측을 테스트합니다.
          </p>
        </div>
      </div>

      {/* Tab navigation */}
      <div className={styles.tabs}>
        {(['single', 'batch'] as Tab[]).map((tab) => (
          <button
            key={tab}
            className={`${styles.tab} ${activeTab === tab ? styles.tabActive : ''}`}
            onClick={() => setActiveTab(tab)}
          >
            {tab === 'single' ? '🔮 단건 예측' : '📊 배치 예측'}
          </button>
        ))}
      </div>

      {/* Description banner */}
      <div className={styles.descBanner}>
        {activeTab === 'single' ? (
          <p>
            <strong>단건 예측</strong>은 하나의 레코드(가맹점/리드/항목)에 대해
            모델 결과를 즉시 확인하는 기능입니다. JSON 형식으로 입력하면
            예측값, 확률, latency를 실시간으로 반환합니다.
          </p>
        ) : (
          <p>
            <strong>배치 예측</strong>은 CSV의 여러 행을 한 번에 예측하는
            기능입니다. 결과 CSV를 서버에 저장하거나 미리보기로 확인할 수 있습니다.
          </p>
        )}
      </div>

      {/* Model selector (shared) */}
      <Card padding="md">
        <p className={styles.sectionTitle}>모델 선택</p>
        <ModelVersionSelector
          selectedModel={selectedModel}
          selectedVersion={selectedVersion}
          onModelChange={(name) => {
            setSelectedModel(name)
            setSelectedVersion('')
          }}
          onVersionChange={setSelectedVersion}
        />
      </Card>

      {/* Form section */}
      <Card padding="lg">
        <p className={styles.sectionTitle}>
          {activeTab === 'single' ? '입력 데이터 및 옵션' : 'CSV 업로드 및 옵션'}
        </p>

        {!selectedModel ? (
          <div className={styles.noModel}>
            <span className={styles.noModelIcon}>⬆️</span>
            <p>먼저 위에서 모델을 선택해 주세요.</p>
          </div>
        ) : activeTab === 'single' ? (
          <SinglePredictForm
            selectedModel={selectedModel}
            selectedVersion={selectedVersion}
          />
        ) : (
          <BatchPredictForm
            selectedModel={selectedModel}
            selectedVersion={selectedVersion}
          />
        )}
      </Card>
    </div>
  )
}
