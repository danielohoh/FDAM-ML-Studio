import { useEffect, useRef, useState } from 'react'
import { useUploadDataset } from '../hooks/useDatasets'
import {
  TASK_LABEL,
  type DatasetTask,
  type UploadPayload,
} from '@/entities/dataset/model/types'
import { Spinner } from '@/shared/ui/States'
import styles from './DatasetUploadModal.module.css'

interface DatasetUploadModalProps {
  onClose: () => void
}

export function DatasetUploadModal({ onClose }: DatasetUploadModalProps) {
  const [file, setFile] = useState<File | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  const [isDragOver, setIsDragOver] = useState(false)
  const [datasetName, setDatasetName] = useState('')
  const [task, setTask] = useState<DatasetTask>('classification')
  const [target, setTarget] = useState('')

  const fileInputRef = useRef<HTMLInputElement>(null)
  const mutation = useUploadDataset()

  // Body scroll lock + Escape key
  useEffect(() => {
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleEscape)

    return () => {
      document.body.style.overflow = prev
      document.removeEventListener('keydown', handleEscape)
    }
  }, [onClose])

  const validateAndSetFile = (f: File) => {
    if (!f.name.toLowerCase().endsWith('.csv')) {
      setFileError('.csv 파일만 업로드 가능합니다.')
      setFile(null)
      return
    }
    setFileError(null)
    setFile(f)
    // Auto-fill dataset name from filename (without extension)
    if (!datasetName) {
      setDatasetName(f.name.replace(/\.csv$/i, ''))
    }
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(true)
  }
  const handleDragLeave = () => setIsDragOver(false)
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(false)
    const dropped = e.dataTransfer.files[0]
    if (dropped) validateAndSetFile(dropped)
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0]
    if (selected) validateAndSetFile(selected)
  }

  const canSubmit =
    !!file &&
    datasetName.trim().length > 0 &&
    (task === 'anomaly' || target.trim().length > 0)

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!canSubmit || mutation.isPending) return

    const payload: UploadPayload = {
      file: file!,
      dataset_name: datasetName.trim(),
      task,
      target: task !== 'anomaly' ? target.trim() : undefined,
    }

    mutation.mutate(payload, {
      onSuccess: () => {
        onClose()
      },
    })
  }

  return (
    <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className={styles.header}>
          <h2 className={styles.title}>데이터셋 업로드</h2>
          <button className={styles.closeButton} onClick={onClose} aria-label="닫기">
            ×
          </button>
        </div>

        {/* Body */}
        <form className={styles.body} onSubmit={handleSubmit}>
          {/* Drop zone */}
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
                  .csv 형식만 지원됩니다
                </span>
              </>
            )}
          </div>
          {fileError && <p className={styles.fileError}>{fileError}</p>}

          {/* Dataset name */}
          <div className={styles.field}>
            <label className={`${styles.label} ${styles.labelRequired}`}>
              데이터셋 이름
            </label>
            <input
              className={styles.input}
              type="text"
              placeholder="예: sales_classification_2024"
              value={datasetName}
              onChange={(e) => setDatasetName(e.target.value)}
            />
          </div>

          {/* Task */}
          <div className={styles.field}>
            <label className={`${styles.label} ${styles.labelRequired}`}>
              작업 유형
            </label>
            <select
              className={styles.select}
              value={task}
              onChange={(e) => setTask(e.target.value as DatasetTask)}
            >
              {(Object.keys(TASK_LABEL) as DatasetTask[]).map((t) => (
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
                <span className={`${styles.label} ${styles.labelRequired}`} />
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
              required={task !== 'anomaly'}
            />
            <span className={styles.hint}>
              {task === 'anomaly'
                ? '이상 감지는 타겟 컬럼 없이도 학습 가능합니다.'
                : 'CSV에서 예측 대상 컬럼명을 입력하세요.'}
            </span>
          </div>

          {/* Mutation error */}
          {mutation.isError && mutation.error && (
            <div className={styles.mutationError}>
              ⚠️ {mutation.error.message}
            </div>
          )}

          {/* Footer */}
          <div className={styles.footer}>
            <button
              type="button"
              className={styles.cancelButton}
              onClick={onClose}
              disabled={mutation.isPending}
            >
              취소
            </button>
            <button
              type="submit"
              className={styles.submitButton}
              disabled={!canSubmit || mutation.isPending}
            >
              {mutation.isPending ? (
                <>
                  <Spinner size="sm" />
                  &nbsp;업로드 중…
                </>
              ) : (
                '업로드'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
