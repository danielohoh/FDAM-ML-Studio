import { useState } from 'react'
import {
  getApiBaseUrl,
  getApiKey,
  setApiBaseUrl,
  setApiKey,
  testApiConnection,
} from '@/shared/api/client'
import { Card } from '@/shared/ui/Card/Card'
import { Spinner } from '@/shared/ui/States'
import styles from './SettingsPage.module.css'

type TestStatus = 'idle' | 'loading' | 'success' | 'error'

export default function SettingsPage() {
  const [baseUrl, setBaseUrlState] = useState(() => getApiBaseUrl())
  const [apiKey, setApiKeyState] = useState(() => getApiKey())
  const [showKey, setShowKey] = useState(false)

  const [testStatus, setTestStatus] = useState<TestStatus>('idle')
  const [testMessage, setTestMessage] = useState('')

  const [saveMsg, setSaveMsg] = useState('')

  async function handleTest() {
    setTestStatus('loading')
    setTestMessage('')
    try {
      const data = await testApiConnection(
        baseUrl.trim() || 'http://localhost:8000',
        apiKey.trim() || undefined,
      )
      setTestStatus('success')
      setTestMessage(
        `연결 성공 ✅ — ${data.app_name} v${data.version} (${data.environment})`,
      )
    } catch (err) {
      setTestStatus('error')
      setTestMessage(
        err instanceof Error
          ? err.message
          : '연결 실패. 서버 URL과 API Key를 확인해 주세요.',
      )
    }
  }

  function handleSave() {
    setApiBaseUrl(baseUrl)
    setApiKey(apiKey)
    setSaveMsg('저장됨 ✓')
    setTimeout(() => setSaveMsg(''), 2500)
  }

  function handleReset() {
    const defaultUrl =
      (import.meta.env.VITE_API_BASE_URL as string | undefined) ??
      'http://localhost:8000'
    setBaseUrlState(defaultUrl)
    setApiKeyState('')
    setApiBaseUrl(defaultUrl)
    setApiKey('')
    setSaveMsg('기본값으로 초기화됨 ✓')
    setTimeout(() => setSaveMsg(''), 2500)
  }

  return (
    <div className={styles.page}>
      <div className={styles.pageHeader}>
        <h1 className={styles.pageTitle}>설정</h1>
        <p className={styles.pageSubtitle}>
          API 서버 연결 정보를 설정합니다. 변경사항은 브라우저 세션에 저장됩니다.
        </p>
      </div>

      {/* API Connection settings */}
      <Card padding="lg">
        <h2 className={styles.sectionTitle}>API 연결 설정</h2>
        <p className={styles.sectionDesc}>
          FastAPI 서버 주소와 인증 키를 설정합니다.
          설정은 브라우저 localStorage에 저장되며 새로고침 후에도 유지됩니다.
        </p>

        <div className={styles.fields}>
          {/* Base URL */}
          <div className={styles.field}>
            <label className={styles.label}>
              API Base URL
            </label>
            <input
              className={styles.input}
              type="url"
              placeholder="http://localhost:8000"
              value={baseUrl}
              onChange={(e) => setBaseUrlState(e.target.value)}
            />
            <span className={styles.hint}>
              FastAPI 서버의 주소입니다. 기본값: <code>http://localhost:8000</code>
            </span>
          </div>

          {/* API Key */}
          <div className={styles.field}>
            <label className={styles.label}>
              API Key
              <span className={styles.labelOptional}>(선택 사항)</span>
            </label>
            <div className={styles.keyInputRow}>
              <input
                className={styles.input}
                type={showKey ? 'text' : 'password'}
                placeholder="ENABLE_API_AUTH=false이면 비워두세요"
                value={apiKey}
                onChange={(e) => setApiKeyState(e.target.value)}
              />
              <button
                type="button"
                className={styles.toggleVisBtn}
                onClick={() => setShowKey((p) => !p)}
                title={showKey ? '숨기기' : '보기'}
              >
                {showKey ? '🙈' : '👁️'}
              </button>
            </div>
            <span className={styles.hint}>
              백엔드에서 <code>ENABLE_API_AUTH=true</code>로 설정된 경우에만
              필요합니다. 비워두면 인증 없이 동작합니다.
            </span>
          </div>
        </div>

        {/* Test result */}
        {testStatus !== 'idle' && (
          <div
            className={`${styles.testResult} ${
              testStatus === 'success'
                ? styles.testSuccess
                : testStatus === 'error'
                  ? styles.testError
                  : ''
            }`}
          >
            {testStatus === 'loading' && (
              <span className={styles.testLoading}>
                <Spinner size="sm" /> 연결 테스트 중…
              </span>
            )}
            {testStatus !== 'loading' && testMessage}
          </div>
        )}

        {/* Action buttons */}
        <div className={styles.actions}>
          <button
            className={styles.testBtn}
            onClick={() => void handleTest()}
            disabled={testStatus === 'loading'}
          >
            {testStatus === 'loading' ? (
              <><Spinner size="sm" />&nbsp;테스트 중…</>
            ) : (
              '🔗 연결 테스트'
            )}
          </button>
          <button className={styles.saveBtn} onClick={handleSave}>
            저장
          </button>
          <button className={styles.resetBtn} onClick={handleReset}>
            기본값으로 초기화
          </button>
          {saveMsg && <span className={styles.saveMsg}>{saveMsg}</span>}
        </div>
      </Card>

      {/* Info card */}
      <Card padding="md">
        <h2 className={styles.sectionTitle}>현재 적용된 설정</h2>
        <div className={styles.infoGrid}>
          <div className={styles.infoRow}>
            <span className={styles.infoLabel}>API Base URL</span>
            <code className={styles.infoValue}>{getApiBaseUrl()}</code>
          </div>
          <div className={styles.infoRow}>
            <span className={styles.infoLabel}>API Key</span>
            <span className={styles.infoValue}>
              {getApiKey() ? `••••••• (${getApiKey().length}자)` : '설정 안 됨'}
            </span>
          </div>
        </div>
      </Card>

      {/* Usage guide */}
      <Card padding="md">
        <h2 className={styles.sectionTitle}>API Key 사용 방법</h2>
        <div className={styles.guideSteps}>
          <div className={styles.guideStep}>
            <span className={styles.guideNum}>1</span>
            <div>
              <p className={styles.guideTitle}>백엔드에서 인증 활성화</p>
              <code className={styles.guideCode}>
                ENABLE_API_AUTH=true{'\n'}
                FDAM_ML_API_KEY=my-secret-key
              </code>
            </div>
          </div>
          <div className={styles.guideStep}>
            <span className={styles.guideNum}>2</span>
            <div>
              <p className={styles.guideTitle}>위 설정에서 API Key 입력</p>
              <p className={styles.guideDesc}>
                API Key 필드에 <code>my-secret-key</code>를 입력하고 저장합니다.
              </p>
            </div>
          </div>
          <div className={styles.guideStep}>
            <span className={styles.guideNum}>3</span>
            <div>
              <p className={styles.guideTitle}>연결 테스트로 확인</p>
              <p className={styles.guideDesc}>
                "연결 테스트" 버튼으로 서버 연결 및 인증이 정상인지 확인합니다.
              </p>
            </div>
          </div>
        </div>
      </Card>
    </div>
  )
}
