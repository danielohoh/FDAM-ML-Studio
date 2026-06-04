import { useEffect, useState } from 'react'
import { useDatasets } from '@/features/datasets/hooks/useDatasets'
import { useCreateTrainingJob } from '../hooks/useTraining'
import {
  METRIC_LABEL,
  MODEL_LABEL,
  STATUS_LABEL,
  STATUS_VARIANT,
  TASK_LABEL,
  TASK_METRICS,
  TASK_MODELS,
  TASK_DISPLAY_METRICS,
  type TrainingJobDetail,
  type TrainingTask,
} from '@/entities/training/model/types'
import { Spinner } from '@/shared/ui/States'
import { StatusBadge } from '@/shared/ui/Badge/StatusBadge'
import styles from './TrainingJobForm.module.css'

interface TrainingJobFormProps {
  onJobCreated?: (job: TrainingJobDetail) => void
}

function formatMetricValue(key: string, value: number): string {
  if (key === 'anomaly_ratio') return `${(value * 100).toFixed(2)}%`
  if (['rmse', 'mae'].includes(key))
    return value.toLocaleString('ko-KR', { maximumFractionDigits: 4 })
  return value.toFixed(4)
}

export function TrainingJobForm({ onJobCreated }: TrainingJobFormProps) {
  const { data: datasets, isLoading: datasetsLoading } = useDatasets()
  const mutation = useCreateTrainingJob()

  // ── Form state ────────────────────────────────────────────────────────────
  const [datasetId, setDatasetId] = useState('')
  const [modelName, setModelName] = useState('')
  const [task, setTask] = useState<TrainingTask>('classification')
  // Empty array = "auto" mode (let backend pick all candidates)
  const [selectedModels, setSelectedModels] = useState<string[]>([])
  const [target, setTarget] = useState('')
  const [primaryMetric, setPrimaryMetric] = useState('')
  const [threshold, setThreshold] = useState('0.5')
  const [promote, setPromote] = useState(false)

  // Reset dependent fields when task changes
  useEffect(() => {
    setSelectedModels([])
    setPrimaryMetric('')
    setTarget('')
  }, [task])

  const availableModels = TASK_MODELS[task]
  const availableMetrics = TASK_METRICS[task]
  const isAutoMode = selectedModels.length === 0

  function handleModelToggle(model: string) {
    setSelectedModels((prev) => {
      if (prev.includes(model)) {
        const next = prev.filter((m) => m !== model)
        return next // empty → auto mode
      }
      return [...prev, model]
    })
  }

  const thresholdNum = parseFloat(threshold)
  const thresholdValid =
    threshold === '' ||
    (!isNaN(thresholdNum) && thresholdNum >= 0 && thresholdNum <= 1)

  const canSubmit =
    !!datasetId &&
    modelName.trim().length > 0 &&
    (task === 'anomaly' || target.trim().length > 0) &&
    thresholdValid

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!canSubmit || mutation.isPending) return

    mutation.mutate(
      {
        dataset_id: datasetId,
        model_name: modelName.trim(),
        task,
        target:
          task !== 'anomaly'
            ? target.trim()
            : target.trim() || undefined,
        models: selectedModels.length > 0 ? selectedModels : undefined,
        primary_metric: primaryMetric || undefined,
        threshold:
          task === 'classification' && threshold !== ''
            ? thresholdNum
            : undefined,
        promote,
      },
      {
        onSuccess: (job) => {
          onJobCreated?.(job)
        },
      },
    )
  }

  // ── Result card after success ─────────────────────────────────────────────
  if (mutation.isSuccess && mutation.data) {
    const job = mutation.data
    const summary = job.metrics_summary
    const displayMetrics = TASK_DISPLAY_METRICS[job.task]

    return (
      <div className={styles.resultCard}>
        <div className={styles.resultHeader}>
          <div className={styles.resultTitleGroup}>
            <span className={styles.resultIcon}>✅</span>
            <div>
              <p className={styles.resultTitle}>학습 완료!</p>
              <p className={styles.resultJobId}>{job.job_id}</p>
            </div>
          </div>
          <StatusBadge
            variant={STATUS_VARIANT[job.status]}
            label={STATUS_LABEL[job.status]}
          />
        </div>

        {job.result_model_name && job.result_version && (
          <div className={styles.resultModel}>
            <span className={styles.resultModelName}>{job.result_model_name}</span>
            <span className={styles.resultModelVersion}>{job.result_version}</span>
            {summary?.promoted && (
              <span className={styles.promotedBadge}>🚀 production 승격됨</span>
            )}
          </div>
        )}

        {job.status === 'failed' && job.error_message && (
          <div className={styles.resultError}>
            ⚠️ {job.error_message}
          </div>
        )}

        {summary && displayMetrics.length > 0 && (
          <div className={styles.metricsGrid}>
            {displayMetrics
              .filter((k) => k in summary.all_metrics)
              .map((key) => (
                <div
                  key={key}
                  className={`${styles.metricItem} ${key === summary.primary_metric ? styles.primaryMetric : ''}`}
                >
                  <span className={styles.metricKey}>
                    {METRIC_LABEL[key] ?? key}
                    {key === summary.primary_metric && (
                      <span className={styles.starMark}> ★</span>
                    )}
                  </span>
                  <span className={styles.metricVal}>
                    {formatMetricValue(key, summary.all_metrics[key])}
                  </span>
                </div>
              ))}
          </div>
        )}

        <button
          type="button"
          className={styles.resetButton}
          onClick={() => mutation.reset()}
        >
          ＋ 새 학습 Job 생성
        </button>
      </div>
    )
  }

  // ── Form ──────────────────────────────────────────────────────────────────
  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      {/* Dataset */}
      <div className={styles.field}>
        <label className={`${styles.label} ${styles.labelRequired}`}>
          데이터셋
        </label>
        <select
          className={styles.select}
          value={datasetId}
          onChange={(e) => setDatasetId(e.target.value)}
          disabled={datasetsLoading}
        >
          <option value="">
            {datasetsLoading ? '데이터셋 로딩 중…' : '데이터셋을 선택하세요'}
          </option>
          {datasets?.map((ds) => (
            <option key={ds.dataset_id} value={ds.dataset_id}>
              {ds.dataset_name} — {ds.dataset_id}
            </option>
          ))}
        </select>
        {datasets?.length === 0 && (
          <span className={styles.hint}>
            등록된 데이터셋이 없습니다. 먼저 데이터셋 화면에서 CSV를 업로드해 주세요.
          </span>
        )}
      </div>

      {/* Model name */}
      <div className={styles.field}>
        <label className={`${styles.label} ${styles.labelRequired}`}>
          모델 이름
        </label>
        <input
          className={styles.input}
          type="text"
          placeholder="예: sales_drop_predictor"
          value={modelName}
          onChange={(e) => setModelName(e.target.value)}
        />
        <span className={styles.hint}>
          학습된 모델을 식별할 이름입니다. 영문, 숫자, 언더스코어 사용을 권장합니다.
        </span>
      </div>

      {/* Task */}
      <div className={styles.field}>
        <label className={`${styles.label} ${styles.labelRequired}`}>
          작업 유형 (Task)
        </label>
        <select
          className={styles.select}
          value={task}
          onChange={(e) => setTask(e.target.value as TrainingTask)}
        >
          {(Object.keys(TASK_LABEL) as TrainingTask[]).map((t) => (
            <option key={t} value={t}>
              {TASK_LABEL[t]}
            </option>
          ))}
        </select>
      </div>

      {/* Target column */}
      <div className={styles.field}>
        <label className={styles.label}>
          타겟 컬럼
          {task === 'anomaly' ? (
            <span className={styles.labelOptional}>(선택 사항)</span>
          ) : (
            <span className={styles.requiredMark}> *</span>
          )}
        </label>
        <input
          className={styles.input}
          type="text"
          placeholder={
            task === 'anomaly'
              ? '예: anomaly_label (비워도 됩니다)'
              : '예: sales_drop_next_month'
          }
          value={target}
          onChange={(e) => setTarget(e.target.value)}
        />
        <span className={styles.hint}>
          {task === 'anomaly'
            ? '이상 감지는 타겟 컬럼 없이도 학습 가능합니다.'
            : 'CSV에서 예측 대상이 되는 컬럼명을 입력하세요.'}
        </span>
      </div>

      {/* Models */}
      <div className={styles.field}>
        <label className={styles.label}>모델 선택</label>
        <div className={styles.modelGroup}>
          {/* auto option */}
          <label
            className={`${styles.checkboxRow} ${styles.autoRow}`}
          >
            <input
              type="checkbox"
              className={styles.checkbox}
              checked={isAutoMode}
              onChange={() => setSelectedModels([])}
            />
            <span className={styles.checkboxLabel}>
              <strong>auto</strong>
              <span className={styles.checkboxDesc}>
                — task에 맞는 후보 모델을 자동으로 학습하고 성능을 비교합니다.
              </span>
            </span>
          </label>

          <div
            className={`${styles.modelSubGroup} ${isAutoMode ? styles.dimmed : ''}`}
          >
            {availableModels.map((m) => (
              <label key={m} className={styles.checkboxRow}>
                <input
                  type="checkbox"
                  className={styles.checkbox}
                  checked={selectedModels.includes(m)}
                  disabled={isAutoMode}
                  onChange={() => {
                    if (isAutoMode) return
                    handleModelToggle(m)
                  }}
                />
                <span className={styles.checkboxLabel}>
                  {MODEL_LABEL[m] ?? m}
                </span>
              </label>
            ))}
          </div>
        </div>
        <span className={styles.hint}>
          특정 모델만 체크하면 해당 모델만 학습합니다. auto를 켜면 모든 후보를 학습하고 최고 성능 모델을 선택합니다.
        </span>
      </div>

      {/* Primary metric */}
      {availableMetrics.length > 0 && (
        <div className={styles.field}>
          <label className={styles.label}>
            기본 평가 지표 (Primary Metric)
          </label>
          <select
            className={styles.select}
            value={primaryMetric}
            onChange={(e) => setPrimaryMetric(e.target.value)}
          >
            <option value="">
              기본값 사용 ({availableMetrics[0]})
            </option>
            {availableMetrics.map((m) => (
              <option key={m} value={m}>
                {METRIC_LABEL[m] ?? m}
              </option>
            ))}
          </select>
          <span className={styles.hint}>
            여러 모델을 학습할 때 최고 모델 선택 기준이 되는 지표입니다.
          </span>
        </div>
      )}

      {/* Threshold (classification only) */}
      {task === 'classification' && (
        <div className={styles.field}>
          <label className={styles.label}>결정 임계값 (Threshold)</label>
          <input
            className={`${styles.input} ${styles.inputNarrow} ${!thresholdValid ? styles.inputError : ''}`}
            type="number"
            min="0"
            max="1"
            step="0.01"
            placeholder="0.5"
            value={threshold}
            onChange={(e) => setThreshold(e.target.value)}
          />
          {!thresholdValid && (
            <span className={styles.fieldError}>
              0에서 1 사이 값을 입력하세요.
            </span>
          )}
          <span className={styles.hint}>
            예측 확률이 이 값 이상이면 양성(Positive)으로 분류합니다.
            0~1 범위. 기본값 0.5.
          </span>
        </div>
      )}

      {/* Promote toggle */}
      <div className={styles.field}>
        <label className={styles.label}>Production 승격 (Promote)</label>
        <div className={styles.toggleRow}>
          <button
            type="button"
            role="switch"
            aria-checked={promote}
            className={`${styles.toggle} ${promote ? styles.toggleOn : ''}`}
            onClick={() => setPromote((p) => !p)}
          >
            <span className={styles.toggleThumb} />
          </button>
          <span className={styles.toggleLabel}>
            {promote
              ? 'ON — 학습 완료 후 production으로 즉시 승격'
              : 'OFF — 승격 없이 experiment 버전으로 저장'}
          </span>
        </div>
        <span className={styles.hint}>
          promote를 켜면 학습 완료 후 해당 모델을 production 버전으로 바로 지정합니다.
          예측 API에서 즉시 사용 가능해집니다.
        </span>
      </div>

      {/* Mutation error */}
      {mutation.isError && mutation.error && (
        <div className={styles.mutationError}>
          ⚠️{' '}
          {mutation.error instanceof Error
            ? mutation.error.message
            : '오류가 발생했습니다.'}
        </div>
      )}

      {/* Submit */}
      <button
        type="submit"
        className={styles.submitButton}
        disabled={!canSubmit || mutation.isPending}
      >
        {mutation.isPending ? (
          <>
            <Spinner size="sm" />
            &nbsp;학습 실행 중… (수십 초 소요될 수 있습니다)
          </>
        ) : (
          '▶ 학습 시작'
        )}
      </button>
    </form>
  )
}
