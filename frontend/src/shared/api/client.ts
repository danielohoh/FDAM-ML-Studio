import axios, {
  type AxiosInstance,
  type InternalAxiosRequestConfig,
  type AxiosError,
} from 'axios'

// ── LocalStorage keys ──────────────────────────────────────────────────────
export const LS_API_BASE_URL = 'fdam_api_base_url'
export const LS_API_KEY = 'fdam_api_key'

function safeGetStorage(key: string): string | null {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

function safeSetStorage(key: string, value: string): void {
  try {
    localStorage.setItem(key, value)
  } catch {
    // ignore (e.g. private browsing quota exceeded)
  }
}

function safeRemoveStorage(key: string): void {
  try {
    localStorage.removeItem(key)
  } catch {
    // ignore
  }
}

// ── FastAPI response envelope ──────────────────────────────────────────────
export interface ApiResponse<T> {
  success: boolean
  message: string
  data: T | null
  request_id: string | null
}

// ── Axios instance ─────────────────────────────────────────────────────────
// Priority: localStorage > env var > hardcoded default
const initialBaseURL =
  safeGetStorage(LS_API_BASE_URL) ||
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ||
  'http://localhost:8000'

const apiClient: AxiosInstance = axios.create({
  baseURL: initialBaseURL,
  timeout: 30_000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// ── Runtime settings (called by SettingsPage) ──────────────────────────────
export function setApiBaseUrl(url: string): void {
  const normalized = url.trim().replace(/\/$/, '') || 'http://localhost:8000'
  safeSetStorage(LS_API_BASE_URL, normalized)
  apiClient.defaults.baseURL = normalized
}

export function setApiKey(key: string): void {
  const trimmed = key.trim()
  if (trimmed) {
    safeSetStorage(LS_API_KEY, trimmed)
  } else {
    safeRemoveStorage(LS_API_KEY)
  }
}

export function getApiBaseUrl(): string {
  return (apiClient.defaults.baseURL as string | undefined) ?? 'http://localhost:8000'
}

export function getApiKey(): string {
  return safeGetStorage(LS_API_KEY) ?? (import.meta.env.VITE_API_KEY as string | undefined) ?? ''
}

// ── Connection test (used by SettingsPage — does NOT mutate the main client) ─
interface MinimalHealthData {
  app_name: string
  version: string
  environment: string
  status: string
}

export async function testApiConnection(
  baseUrl: string,
  apiKey?: string,
): Promise<MinimalHealthData> {
  const testClient = axios.create({
    baseURL: baseUrl.trim().replace(/\/$/, ''),
    timeout: 5_000,
  })
  if (apiKey?.trim()) {
    testClient.defaults.headers.common['X-API-Key'] = apiKey.trim()
  }
  const r = await testClient.get<ApiResponse<MinimalHealthData>>('/health')
  const data = r.data?.data
  if (!data) throw new Error('서버 응답이 올바르지 않습니다.')
  return data
}

// ── Request interceptor: inject API key (reads localStorage each request) ──
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const apiKey = getApiKey()
    if (apiKey) {
      config.headers.set('X-API-Key', apiKey)
    }
    return config
  },
  (error: unknown) => Promise.reject(error),
)

// ── Response interceptor: normalize errors to Korean-friendly messages ──────
interface FastApiError {
  detail?: string | Array<{ msg: string; loc: string[] }>
  message?: string
}

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<FastApiError>) => {
    const status = error.response?.status

    if (!error.response) {
      return Promise.reject(
        new Error('서버에 연결할 수 없습니다. FastAPI 서버가 실행 중인지 확인해 주세요.'),
      )
    }

    if (status === 401) {
      return Promise.reject(new Error('인증이 필요합니다. X-API-Key를 확인해 주세요.'))
    }

    if (status === 404) {
      return Promise.reject(new Error('리소스를 찾을 수 없습니다.'))
    }

    if (status === 422) {
      const detail = error.response.data?.detail
      const msg = Array.isArray(detail)
        ? detail.map((d) => `${d.loc.join('.')}: ${d.msg}`).join(', ')
        : String(detail ?? '입력값을 확인해 주세요.')
      return Promise.reject(new Error(`유효성 오류: ${msg}`))
    }

    if (status !== undefined && status >= 500) {
      return Promise.reject(new Error('서버 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.'))
    }

    return Promise.reject(error)
  },
)

export default apiClient
