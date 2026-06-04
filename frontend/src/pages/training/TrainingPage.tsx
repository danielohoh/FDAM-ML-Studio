import { useState } from 'react'
import { TrainingJobForm } from '@/features/training/ui/TrainingJobForm'
import { TrainingJobList } from '@/features/training/ui/TrainingJobList'
import { TrainingJobDetailModal } from '@/features/training/ui/TrainingJobDetailModal'
import { Card } from '@/shared/ui/Card/Card'
import { useTrainingJobs } from '@/features/training/hooks/useTraining'
import styles from './TrainingPage.module.css'

export default function TrainingPage() {
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null)
  const { data: jobs } = useTrainingJobs()

  return (
    <div className={styles.page}>
      {/* Page header */}
      <div className={styles.pageHeader}>
        <div>
          <h1 className={styles.pageTitle}>학습 Job</h1>
          <p className={styles.pageSubtitle}>
            등록된 데이터셋을 선택하고 ML 모델을 학습합니다.
            학습이 완료되면 결과 지표와 최고 모델을 확인할 수 있습니다.
          </p>
        </div>
      </div>

      {/* Create section */}
      <Card padding="lg">
        <div className={styles.sectionHeader}>
          <h2 className={styles.sectionTitle}>새 학습 Job 생성</h2>
          <p className={styles.sectionSubtitle}>
            데이터셋을 선택하고 학습 옵션을 설정한 후 시작 버튼을 누르세요.
            학습은 서버에서 동기적으로 실행됩니다.
          </p>
        </div>
        <TrainingJobForm onJobCreated={() => setSelectedJobId(null)} />
      </Card>

      {/* Jobs list section */}
      <div>
        <div className={styles.listHeader}>
          <h2 className={styles.sectionTitle}>최근 학습 Job</h2>
          <span className={styles.listCount}>
            {jobs ? `총 ${jobs.length}개` : ''}
          </span>
        </div>
        <p className={styles.listSubtitle}>
          Job을 클릭하면 상세 결과 및 성능 지표를 확인할 수 있습니다.
        </p>
        <TrainingJobList onSelectJob={setSelectedJobId} />
      </div>

      {/* Detail modal */}
      {selectedJobId && (
        <TrainingJobDetailModal
          jobId={selectedJobId}
          onClose={() => setSelectedJobId(null)}
        />
      )}
    </div>
  )
}
