import { useState } from 'react'
import { usePredictSingle } from '../hooks/usePredictions'
import { useModels, useModelDetail } from '@/features/models/hooks/useModels'
import { Spinner } from '@/shared/ui/States'
import styles from './SinglePredictForm.module.css'

interface SinglePredictFormProps {
  selectedModel: string
  selectedVersion: string  // "" = production auto
}

function copyToClipboard(text: string) {
  void navigator.clipboard.writeText(text)
}

function formatPrediction(task: string, prediction: number): string {
  if (task === 'classification') return `${prediction} (${prediction === 1 ? '양성' : '음성'})`
  if (task === 'anomaly') return `${prediction} (${prediction === -1 ? '이상' : '정상'})`
  return prediction.toFixed(4)
}

export function SinglePredictForm({
  selectedModel,
  selectedVersion,
}: SinglePredictFormProps) {
  const [inputJson, setInputJson] = useState('')
  const [jsonError, setJsonError] = useState<string | null>(null)
  const [threshold, setThreshold] = useState('')
  const [logEnabled, setLogEnabled] = useState(true)
  const [caller, setCaller] = useState('frontend')
  const [showRaw, setShowRaw] = useState(false)
  const [copied, setCopied] = useState(false)

  const mutation = usePredictSingle()

  // For example JSON generation — fetch model detail (cached)
  const { data: models } = useModels()
  const selectedModelSummary = models?.find(
    (m) => m.model_name === selectedModel,
  )
  const effectiveVersion =
    selectedVersion ||
    selectedModelSummary?.production_version ||
    selectedModelSummary?.latest_version ||
    null

  const { data: modelDetail } = useModelDetail(
    selectedModel || null,
    effectiveVersion,
  )

  const isClassification =
    selectedModelSummary?.task === 'classification' ||
    modelDetail?.task === 'classification'

  const thresholdNum = parseFloat(threshold)
  const thresholdValid =
    threshold === '' ||
    (!isNaN(thresholdNum) && thresholdNum >= 0 && thresholdNum <= 1)

  function handleExampleJson() {
    const schema = modelDetail?.feature_schema as {
      numeric_features?: string[]
      categorical_features?: string[]
    } | null
    const numericFeatures: string[] = schema?.numeric_features ?? []
    const categoricalFeatures: string[] = schema?.categorical_features ?? []

    if (numericFeatures.length > 0 || categoricalFeatures.length > 0) {
      const example: Record<string, unknown> = {}
      for (const f of numericFeatures) example[f] = 0
      for (const f of categoricalFeatures) example[f] = 'value'
      setInputJson(JSON.stringify(example, null, 2))
    } else {
      setInputJson('{\n  "feature1": 0,\n  "feature2": "value"\n}')
    }
    setJsonError(null)
  }

  function handleJsonChange(val: string) {
    setInputJson(val)
    setJsonError(null)
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!selectedModel) return

    // Validate JSON
    let parsed: Record<string, unknown>
    try {
      parsed = JSON.parse(inputJson) as Record<string, unknown>
      if (typeof parsed !== 'object' || Array.isArray(parsed)) {
        setJsonError('JSON 객체({})를 입력해 주세요.')
        return
      }
    } catch {
      setJsonError('JSON 형식이 올바르지 않습니다.')
      return
    }

    mutation.mutate({
      modelName: selectedModel,
      payload: {
        input_data: parsed,
        version: selectedVersion || undefined,
        threshold:
          isClassification && threshold !== '' ? thresholdNum : undefined,
        log: logEnabled,
        caller: caller.trim() || 'frontend',
      },
    })
  }

  function handleReset() {
    mutation.reset()
    setShowRaw(false)
  }

  // ── Result card ──────────────────────────────────────────────────────────
  if (mutation.isSuccess && mutation.data) {
    const r = mutation.data

    return (
      <div className={styles.resultSection}>
        <div className={styles.resultCard}>
          {/* Header */}
          <div className={styles.resultHeader}>
            <div className={styles.resultTitleGroup}>
              <span className={styles.resultIcon}>🔮</span>
              <div>
                <p className={styles.resultTitle}>예측 완료</p>
                <p className={styles.resultMeta}>
                  {r.model_name} {r.version} · {r.latency_ms.toFixed(1)}ms
                </p>
              </div>
            </div>
            {r.request_id && (
              <span className={styles.requestId}>{r.request_id}</span>
            )}
          </div>

          {/* Primary result */}
          <div className={styles.primaryResult}>
            <div className={styles.predictionBlock}>
              <span className={styles.predLabel}>예측 결과</span>
              <span className={styles.predValue}>
                {formatPrediction(r.task, r.prediction)}
              </span>
              {r.prediction_label && (
                <span className={styles.predTag}>{r.prediction_label}</span>
              )}
            </div>

            {r.probability !== null && (
              <div className={styles.probabilityBlock}>
                <span className={styles.predLabel}>양성 확률</span>
                <span className={styles.probValue}>
                  {(r.probability * 100).toFixed(1)}%
                </span>
                <div className={styles.probBar}>
                  <div
                    className={styles.probFill}
                    style={{ width: `${r.probability * 100}%` }}
                  />
                </div>
              </div>
            )}

            {r.score !== null && (
              <div className={styles.predictionBlock}>
                <span className={styles.predLabel}>이상 점수</span>
                <span className={styles.predValue}>{r.score.toFixed(4)}</span>
              </div>
            )}
          </div>

          {/* Detail grid */}
          <div className={styles.detailGrid}>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>모델</span>
              <span className={styles.detailValue}>{r.model_name}</span>
            </div>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>버전</span>
              <span className={styles.detailValueMono}>{r.version}</span>
            </div>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>Task</span>
              <span className={styles.detailValue}>{r.task}</span>
            </div>
            <div className={styles.detailItem}>
              <span className={styles.detailLabel}>Latency</span>
              <span className={styles.detailValue}>{r.latency_ms.toFixed(1)}ms</span>
            </div>
            {r.threshold !== null && (
              <div className={styles.detailItem}>
                <span className={styles.detailLabel}>Threshold</span>
                <span className={styles.detailValue}>{r.threshold}</span>
              </div>
            )}
            {r.request_id && (
              <div className={`${styles.detailItem} ${styles.detailFull}`}>
                <span className={styles.detailLabel}>Request ID</span>
                <span className={styles.detailValueMono}>{r.request_id}</span>
              </div>
            )}
          </div>

          {/* Warnings */}
          {r.warnings.length > 0 && (
            <div className={styles.warnings}>
              {r.warnings.map((w, i) => (
                <p key={i} className={styles.warningItem}>
                  ⚠️ {w}
                </p>
              ))}
            </div>
          )}

          {/* Raw JSON accordion */}
          <details
            className={styles.rawJson}
            open={showRaw}
            onToggle={(e) =>
              setShowRaw((e.target as HTMLDetailsElement).open)
            }
          >
            <summary className={styles.rawSummary}>
              원본 JSON 응답 보기
            </summary>
            <div className={styles.rawContent}>
              <button
                type="button"
                className={styles.copyBtn}
                onClick={() => {
                  copyToClipboard(JSON.stringify(r, null, 2))
                  setCopied(true)
                  setTimeout(() => setCopied(false), 2000)
                }}
              >
                {copied ? '✓ 복사됨' : '복사'}
              </button>
              <pre className={styles.rawPre}>{JSON.stringify(r, null, 2)}</pre>
            </div>
          </details>
        </div>

        <button
          type="button"
          className={styles.resetButton}
          onClick={handleReset}
        >
          ↩ 다시 예측하기
        </button>
      </div>
    )
  }

  // ── Form ──────────────────────────────────────────────────────────────────
  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      {/* Input JSON */}
      <div className={styles.field}>
        <div className={styles.labelRow}>
          <label className={`${styles.label} ${styles.labelRequired}`}>
            입력 데이터 (JSON)
          </label>
          <button
            type="button"
            className={styles.exampleBtn}
            onClick={handleExampleJson}
            disabled={!selectedModel}
            title={
              modelDetail
                ? '이 모델의 특성 목록으로 예시를 채웁니다.'
                : '모델을 선택하면 특성 목록 기반 예시를 제공합니다.'
            }
          >
            예시 JSON
          </button>
        </div>
        <textarea
          className={`${styles.textarea} ${jsonError ? styles.textareaError : ''}`}
          value={inputJson}
          onChange={(e) => handleJsonChange(e.target.value)}
          placeholder={'{\n  "store_id": "S0001",\n  "sales_30d": 54570756,\n  "qscv_score": 82.35\n}'}
          rows={8}
          spellCheck={false}
        />
        {jsonError && (
          <span className={styles.fieldError}>{jsonError}</span>
        )}
        <span className={styles.hint}>
          모델이 기대하는 특성 키-값을 JSON 형식으로 입력하세요.
          특성 목록은 모델 레지스트리 상세 화면에서 확인할 수 있습니다.
        </span>
      </div>

      {/* Threshold (classification only) */}
      {isClassification && (
        <div className={styles.field}>
          <label className={styles.label}>결정 임계값 (Threshold)</label>
          <input
            className={`${styles.input} ${styles.inputNarrow} ${!thresholdValid ? styles.inputError : ''}`}
            type="number"
            min="0"
            max="1"
            step="0.01"
            placeholder="기본값 사용 (모델 저장 임계값)"
            value={threshold}
            onChange={(e) => setThreshold(e.target.value)}
          />
          {!thresholdValid && (
            <span className={styles.fieldError}>
              0에서 1 사이 값을 입력하세요.
            </span>
          )}
          <span className={styles.hint}>
            비워두면 모델에 저장된 임계값이 사용됩니다.
          </span>
        </div>
      )}

      {/* Options row */}
      <div className={styles.optionsRow}>
        {/* Log toggle */}
        <div className={styles.toggleField}>
          <button
            type="button"
            role="switch"
            aria-checked={logEnabled}
            className={`${styles.toggle} ${logEnabled ? styles.toggleOn : ''}`}
            onClick={() => setLogEnabled((p) => !p)}
          >
            <span className={styles.toggleThumb} />
          </button>
          <div>
            <span className={styles.toggleLabel}>예측 로그 기록</span>
            <span className={styles.hint}>(log=true: request_id 반환)</span>
          </div>
        </div>

        {/* Caller */}
        <div className={styles.callerField}>
          <label className={styles.label}>Caller</label>
          <input
            className={`${styles.input} ${styles.inputNarrow}`}
            type="text"
            placeholder="frontend"
            value={caller}
            onChange={(e) => setCaller(e.target.value)}
          />
        </div>
      </div>

      {/* Error */}
      {mutation.isError && mutation.error && (
        <div className={styles.mutationError}>
          ⚠️{' '}
          {mutation.error instanceof Error
            ? mutation.error.message
            : '예측 중 오류가 발생했습니다.'}
        </div>
      )}

      {/* Submit */}
      <button
        type="submit"
        className={styles.submitButton}
        disabled={
          !selectedModel ||
          !inputJson.trim() ||
          !thresholdValid ||
          mutation.isPending
        }
      >
        {mutation.isPending ? (
          <>
            <Spinner size="sm" />
            &nbsp;예측 실행 중…
          </>
        ) : (
          '▶ 예측 실행'
        )}
      </button>
    </form>
  )
}
