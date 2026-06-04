import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { getHealth } from '@/shared/api/health'
import { useDatasets } from '@/features/datasets/hooks/useDatasets'
import { useTrainingJobs } from '@/features/training/hooks/useTraining'
import { useModels } from '@/features/models/hooks/useModels'
import { Card } from '@/shared/ui/Card/Card'
import { StatusBadge } from '@/shared/ui/Badge/StatusBadge'
import { Spinner } from '@/shared/ui/States'
import {
  STATUS_LABEL,
  STATUS_VARIANT,
  type JobStatus,
} from '@/entities/training/model/types'
import styles from './DashboardPage.module.css'

// ── Workflow steps ─────────────────────────────────────────────────────────
const WORKFLOW_STEPS = [
  {
    step: 1,
    icon: '📁',
    title: '데이터셋 업로드',
    desc: 'CSV 파일을 업로드하고 컬럼 구조를 분석합니다.',
    path: '/datasets',
  },
  {
    step: 2,
    icon: '🔧',
    title: '학습 Job 생성',
    desc: '데이터셋을 선택하고 ML 모델을 학습시킵니다.',
    path: '/training',
  },
  {
    step: 3,
    icon: '🤖',
    title: '모델 Production 승격',
    desc: '학습된 모델을 버전별로 관리하고 배포합니다.',
    path: '/models',
  },
  {
    step: 4,
    icon: '🔮',
    title: '예측 테스트',
    desc: 'Production 모델로 단건 또는 배치 예측을 실행합니다.',
    path: '/predictions',
  },
]

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString('ko-KR', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export default function DashboardPage() {
  const navigate = useNavigate()

  const { data: health, isLoading: healthLoading, isError: healthError, error: healthErr, refetch: refetchHealth } = useQuery({
    queryKey: ['health'],
    queryFn: getHealth,
    refetchInterval: 30_000,
    retry: 1,
  })

  const { data: datasets } = useDatasets()
  const { data: jobs } = useTrainingJobs()
  const { data: models } = useModels()

  // ── Derived stats ────────────────────────────────────────────────────────
  const totalDatasets = datasets?.length ?? null
  const totalJobs = jobs?.length ?? null
  const totalModels = models?.length ?? null
  const productionCount = models?.filter((m) => m.production_version !== null).length ?? null

  // ── Recent items (newest first) ──────────────────────────────────────────
  const recentJobs = jobs?.slice(0, 5) ?? []
  const recentModels = models
    ?.slice()
    .sort((a, b) =>
      new Date(b.latest_created_at).getTime() -
      new Date(a.latest_created_at).getTime(),
    )
    .slice(0, 5) ?? []

  return (
    <div className={styles.page}>
      {/* Page Header */}
      <div className={styles.pageHeader}>
        <h1 className={styles.pageTitle}>대시보드</h1>
        <p className={styles.pageSubtitle}>FDAM ML Studio 전체 현황을 한눈에 확인합니다.</p>
      </div>

      {/* Server Status */}
      <Card className={styles.statusCard}>
        <div className={styles.statusRow}>
          <span className={styles.statusLabel}>FastAPI 서버 상태</span>
          {healthLoading && <Spinner size="sm" />}
          {!healthLoading && !healthError && health && (
            <>
              <StatusBadge variant="success" label="정상" />
              <span className={styles.statusMeta}>
                {health.app_name} · v{health.version} · {health.environment}
              </span>
            </>
          )}
          {!healthLoading && healthError && (
            <>
              <StatusBadge variant="danger" label="연결 실패" />
              <button className={styles.retryBtn} onClick={() => void refetchHealth()}>
                재시도
              </button>
            </>
          )}
        </div>
        {healthError && (
          <p className={styles.offlineMessage}>
            ⚠️ FastAPI 서버에 연결할 수 없습니다.{' '}
            <code>uvicorn src.api.main:app --reload</code>로 서버를 실행한 후
            새로고침하거나 재시도해 주세요.
            {healthErr instanceof Error ? ` (${healthErr.message})` : ''}
          </p>
        )}
      </Card>

      {/* Stats row */}
      <div className={styles.statsGrid}>
        <Card padding="md" hoverable onClick={() => navigate('/datasets')}>
          <div className={styles.statCard}>
            <span className={styles.statIcon}>📁</span>
            <div>
              <p className={styles.statValue}>
                {totalDatasets === null ? <Spinner size="sm" /> : totalDatasets}
              </p>
              <p className={styles.statLabel}>데이터셋</p>
            </div>
          </div>
        </Card>
        <Card padding="md" hoverable onClick={() => navigate('/training')}>
          <div className={styles.statCard}>
            <span className={styles.statIcon}>🔧</span>
            <div>
              <p className={styles.statValue}>
                {totalJobs === null ? <Spinner size="sm" /> : totalJobs}
              </p>
              <p className={styles.statLabel}>학습 Job</p>
            </div>
          </div>
        </Card>
        <Card padding="md" hoverable onClick={() => navigate('/models')}>
          <div className={styles.statCard}>
            <span className={styles.statIcon}>🤖</span>
            <div>
              <p className={styles.statValue}>
                {totalModels === null ? <Spinner size="sm" /> : totalModels}
              </p>
              <p className={styles.statLabel}>전체 모델</p>
            </div>
          </div>
        </Card>
        <Card padding="md" hoverable onClick={() => navigate('/models')}>
          <div className={styles.statCard}>
            <span className={styles.statIcon}>🚀</span>
            <div>
              <p className={`${styles.statValue} ${styles.statValueProd}`}>
                {productionCount === null ? <Spinner size="sm" /> : productionCount}
              </p>
              <p className={styles.statLabel}>Production 모델</p>
            </div>
          </div>
        </Card>
      </div>

      {/* Recommended workflow */}
      <div>
        <h2 className={styles.sectionTitle}>추천 사용 순서</h2>
        <div className={styles.workflowRow}>
          {WORKFLOW_STEPS.map(({ step, icon, title, desc, path }, idx) => (
            <div key={step} className={styles.workflowStep}>
              <div className={styles.workflowStepInner}>
                <div className={styles.stepBadge}>{step}</div>
                <span className={styles.stepIcon}>{icon}</span>
                <p className={styles.stepTitle}>{title}</p>
                <p className={styles.stepDesc}>{desc}</p>
                <button
                  className={styles.stepBtn}
                  onClick={() => navigate(path)}
                >
                  바로가기 →
                </button>
              </div>
              {idx < WORKFLOW_STEPS.length - 1 && (
                <span className={styles.workflowArrow}>›</span>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Recent sections */}
      <div className={styles.recentGrid}>
        {/* Recent jobs */}
        <div>
          <div className={styles.recentHeader}>
            <h2 className={styles.sectionTitle}>최근 학습 Job</h2>
            <button className={styles.moreBtn} onClick={() => navigate('/training')}>
              전체 보기 →
            </button>
          </div>
          {recentJobs.length === 0 ? (
            <Card padding="md">
              <p className={styles.emptyText}>
                {jobs === undefined ? '로딩 중…' : '학습 Job이 없습니다.'}
              </p>
            </Card>
          ) : (
            <Card padding="sm">
              <div className={styles.recentTableWrap}>
                <table className={styles.recentTable}>
                  <thead>
                    <tr>
                      <th>모델명</th>
                      <th>Task</th>
                      <th>상태</th>
                      <th>생성</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentJobs.map((job) => (
                      <tr
                        key={job.job_id}
                        className={styles.recentRow}
                        onClick={() => navigate('/training')}
                      >
                        <td>
                          <span className={styles.recentName}>{job.model_name}</span>
                          <span className={styles.recentId}>{job.job_id}</span>
                        </td>
                        <td>
                          <span className={styles.taskTag}>{job.task}</span>
                        </td>
                        <td>
                          <StatusBadge
                            variant={STATUS_VARIANT[job.status as JobStatus] ?? 'neutral'}
                            label={STATUS_LABEL[job.status as JobStatus] ?? job.status}
                          />
                        </td>
                        <td className={styles.dateCell}>
                          {formatDate(job.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>

        {/* Recent models */}
        <div>
          <div className={styles.recentHeader}>
            <h2 className={styles.sectionTitle}>최근 모델</h2>
            <button className={styles.moreBtn} onClick={() => navigate('/models')}>
              전체 보기 →
            </button>
          </div>
          {recentModels.length === 0 ? (
            <Card padding="md">
              <p className={styles.emptyText}>
                {models === undefined ? '로딩 중…' : '등록된 모델이 없습니다.'}
              </p>
            </Card>
          ) : (
            <Card padding="sm">
              <div className={styles.recentTableWrap}>
                <table className={styles.recentTable}>
                  <thead>
                    <tr>
                      <th>모델명</th>
                      <th>Production</th>
                      <th>알고리즘</th>
                      <th>최신 생성</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recentModels.map((m) => (
                      <tr
                        key={m.model_name}
                        className={styles.recentRow}
                        onClick={() => navigate('/models')}
                      >
                        <td>
                          <span className={styles.recentName}>{m.model_name}</span>
                          <span className={styles.taskTag}>{m.task}</span>
                        </td>
                        <td>
                          {m.production_version ? (
                            <span className={styles.prodVersion}>{m.production_version}</span>
                          ) : (
                            <span className={styles.noProd}>—</span>
                          )}
                        </td>
                        <td className={styles.algCell}>{m.latest_algorithm}</td>
                        <td className={styles.dateCell}>
                          {formatDate(m.latest_created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
