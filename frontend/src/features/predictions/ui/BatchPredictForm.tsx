import { useRef, useState } from 'react'
import { usePredictBatch } from '../hooks/usePredictions'
import { useModels } from '@/features/models/hooks/useModels'
import { downloadPredictionCsv } from '@/entities/prediction/api/predictionApi'
import { PREDICTION_HIGHLIGHT_COLS } from '@/entities/prediction/model/types'
import { Spinner } from '@/shared/ui/States'
import styles from './BatchPredictForm.module.css'

interface BatchPredictFormProps {
  selectedModel: string
  selectedVersion: string  // "" = production auto
}

function copyToClipboard(text: string) {
  void navigator.clipboard.writeText(text)
}

function isPredictionCol(col: string): boolean {
  return PREDICTION_HIGHLIGHT_COLS.has(col) || col.includes('prediction')
}

export function BatchPredictForm({
  selectedModel,
  selectedVersion,
}: BatchPredictFormProps) {
  const [file, setFile] = useState<File | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  const [isDragOver, setIsDragOver] = useState(false)
  const [threshold, setThreshold] = useState('')
  const [saveOutput, setSaveOutput] = useState(false)
  const [logEnabled, setLogEnabled] = useState(true)
  const [caller, setCaller] = useState('frontend')
  const [pathCopied, setPathCopied] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState<string | null>(null)

  const fileInputRef = useRef<HTMLInputElement>(null)
  const mutation = usePredictBatch()

  const { data: models } = useModels()
  const selectedModelSummary = models?.find(
    (m) => m.model_name === selectedModel,
  )
  const isClassification = selectedModelSummary?.task === 'classification'

  const thresholdNum = parseFloat(threshold)
  const thresholdValid =
    threshold === '' ||
    (!isNaN(thresholdNum) && thresholdNum >= 0 && thresholdNum <= 1)

  function validateAndSetFile(f: File) {
    if (!f.name.toLowerCase().endsWith('.csv')) {
      setFileError('.csv 파일만 업로드 가능합니다.')
      setFile(null)
      return
    }
    setFileError(null)
    setFile(f)
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(true)
  }
  const handleDragLeave = () => setIsDragOver(false)
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(false)
    const f = e.dataTransfer.files[0]
    if (f) validateAndSetFile(f)
  }
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]
    if (f) validateAndSetFile(f)
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!selectedModel || !file) return

    mutation.mutate({
      modelName: selectedModel,
      payload: {
        file,
        version: selectedVersion || undefined,
        threshold:
          isClassification && threshold !== '' ? thresholdNum : undefined,
        save_output: saveOutput,
        log: logEnabled,
        caller: caller.trim() || 'frontend',
      },
    })
  }

  function handleReset() {
    mutation.reset()
    setFile(null)
    setFileError(null)
  }

  // ── Result ────────────────────────────────────────────────────────────────
  if (mutation.isSuccess && mutation.data) {
    const r = mutation.data
    const columns = r.preview.length > 0 ? Object.keys(r.preview[0]) : []

    return (
      <div className={styles.resultSection}>
        {/* Summary card */}
        <div className={styles.summaryCard}>
          <div className={styles.summaryHeader}>
            <span className={styles.summaryIcon}>📊</span>
            <div>
              <p className={styles.summaryTitle}>배치 예측 완료</p>
              <p className={styles.summaryMeta}>
                {r.model_name} {r.version} · {r.n_rows.toLocaleString()}행 처리
              </p>
            </div>
          </div>

          <div className={styles.summaryGrid}>
            <div className={styles.summaryItem}>
              <span className={styles.summaryLabel}>예측 행 수</span>
              <span className={styles.summaryValue}>{r.n_rows.toLocaleString()}</span>
            </div>
            <div className={styles.summaryItem}>
              <span className={styles.summaryLabel}>모델</span>
              <span className={styles.summaryValue}>{r.model_name}</span>
            </div>
            <div className={styles.summaryItem}>
              <span className={styles.summaryLabel}>버전</span>
              <span className={`${styles.summaryValue} ${styles.valueMono}`}>{r.version}</span>
            </div>
          </div>

          {r.output_path && (
            <div className={styles.outputPath}>
              <span className={styles.outputLabel}>저장 경로</span>
              <div className={styles.outputPathRow}>
                <span className={styles.outputPathValue}>{r.output_path}</span>
                <button
                  type="button"
                  className={styles.copyBtn}
                  onClick={() => {
                    copyToClipboard(r.output_path!)
                    setPathCopied(true)
                    setTimeout(() => setPathCopied(false), 2000)
                  }}
                >
                  {pathCopied ? '✓ 복사됨' : '복사'}
                </button>
                <button
                  type="button"
                  className={styles.downloadBtn}
                  disabled={downloading}
                  onClick={async () => {
                    setDownloading(true)
                    setDownloadError(null)
                    try {
                      await downloadPredictionCsv(r.output_path!)
                    } catch (err) {
                      setDownloadError(
                        err instanceof Error ? err.message : '다운로드에 실패했습니다.',
                      )
                    } finally {
                      setDownloading(false)
                    }
                  }}
                >
                  {downloading ? '다운로드 중…' : '⬇ 다운로드'}
                </button>
              </div>
              {downloadError && (
                <p className={styles.fieldError}>{downloadError}</p>
              )}
            </div>
          )}
        </div>

        {/* Preview table */}
        {r.preview.length > 0 && (
          <div>
            <p className={styles.previewTitle}>
              결과 미리보기 (상위 {r.preview.length}행)
              <span className={styles.previewNote}>
                — 하이라이트된 열이 예측 결과입니다.
              </span>
            </p>
            <div className={styles.tableWrapper}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    {columns.map((col) => (
                      <th
                        key={col}
                        className={`${styles.th} ${isPredictionCol(col) ? styles.thPred : ''}`}
                      >
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {r.preview.map((row, i) => (
                    <tr key={i} className={styles.tr}>
                      {columns.map((col) => {
                        const val = row[col]
                        const isPred = isPredictionCol(col)
                        return (
                          <td
                            key={col}
                            className={`${styles.td} ${isPred ? styles.tdPred : ''}`}
                          >
                            {val === null || val === undefined
                              ? '—'
                              : typeof val === 'number'
                                ? Number.isInteger(val)
                                  ? String(val)
                                  : val.toFixed(4)
                                : String(val)}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        <button type="button" className={styles.resetButton} onClick={handleReset}>
          ↩ 다시 예측하기
        </button>
      </div>
    )
  }

  // ── Form ──────────────────────────────────────────────────────────────────
  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      {/* CSV Upload */}
      <div className={styles.field}>
        <label className={`${styles.label} ${styles.labelRequired}`}>
          CSV 파일
        </label>
        <div
          className={`${styles.dropZone} ${isDragOver ? styles.dropZoneActive : ''}`}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv"
            style={{ display: 'none' }}
            onChange={handleFileChange}
          />
          <span className={styles.dropIcon}>{file ? '📄' : '📁'}</span>
          {file ? (
            <span className={styles.fileSelected}>{file.name}</span>
          ) : (
            <>
              <span className={styles.dropPrimary}>
                CSV 파일을 드래그하거나 클릭해서 선택
              </span>
              <span className={styles.dropSecondary}>
                .csv 형식만 지원 · 모델이 기대하는 특성 컬럼이 포함되어야 합니다.
              </span>
            </>
          )}
        </div>
        {fileError && <p className={styles.fieldError}>{fileError}</p>}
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
            <span className={styles.fieldError}>0에서 1 사이 값을 입력하세요.</span>
          )}
        </div>
      )}

      {/* Options */}
      <div className={styles.optionsRow}>
        {/* Save output toggle */}
        <div className={styles.toggleField}>
          <button
            type="button"
            role="switch"
            aria-checked={saveOutput}
            className={`${styles.toggle} ${saveOutput ? styles.toggleOn : ''}`}
            onClick={() => setSaveOutput((p) => !p)}
          >
            <span className={styles.toggleThumb} />
          </button>
          <div>
            <span className={styles.toggleLabel}>결과 CSV 저장</span>
            <span className={styles.hint}>
              (save_output=true: 서버 outputs/ 에 저장)
            </span>
          </div>
        </div>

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
            <span className={styles.toggleLabel}>배치 로그 기록</span>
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
            : '배치 예측 중 오류가 발생했습니다.'}
        </div>
      )}

      {/* Submit */}
      <button
        type="submit"
        className={styles.submitButton}
        disabled={
          !selectedModel || !file || !thresholdValid || mutation.isPending
        }
      >
        {mutation.isPending ? (
          <>
            <Spinner size="sm" />
            &nbsp;배치 예측 실행 중… (시간이 걸릴 수 있습니다)
          </>
        ) : (
          '▶ 배치 예측 실행'
        )}
      </button>
    </form>
  )
}
