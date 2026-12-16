import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { clearTokens, loadTokens, saveTokens, type Tokens } from '@/services/tokens'

if (!import.meta.env.VITE_API_URL) {
  throw new Error('VITE_API_URL is not set. Copy .env.example to .env.')
}

// The free server sleeps when nobody uses it and needs about a minute to wake up.
const options = { baseURL: import.meta.env.VITE_API_URL, timeout: 90_000 }

export const api = axios.create(options)
// Has no interceptors, so a failed refresh cannot trigger another refresh.
const refreshClient = axios.create(options)

interface RetriableConfig extends InternalAxiosRequestConfig {
  retried?: boolean
}

let onSessionExpired = () => {}
export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler
}

api.interceptors.request.use((config) => {
  const tokens = loadTokens()
  if (tokens) config.headers.Authorization = `Bearer ${tokens.access_token}`
  return config
})

/** Called when the site opens, so the server is awake by the time someone logs in. */
export function wakeServer() {
  refreshClient.get('/health').catch(() => {})
}

let refreshing: Promise<void> | null = null

/** Requests that fail together share one refresh call. */
function refreshTokens(): Promise<void> {
  refreshing ??= refreshClient
    .post<Tokens>('/auth/refresh', { refresh_token: loadTokens()?.refresh_token })
    .then(({ data }) => saveTokens(data))
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

api.interceptors.response.use(undefined, async (error: AxiosError) => {
  const config = error.config as RetriableConfig | undefined
  if (error.response?.status !== 401 || !config || config.retried || !loadTokens()) throw error
  config.retried = true
  try {
    await refreshTokens()
  } catch (refreshError) {
    // Keep the session when the refresh failed only because the network or server is down.
    const status = axios.isAxiosError(refreshError) ? refreshError.response?.status : undefined
    if (status === 401 || status === 403) {
      clearTokens()
      onSessionExpired()
    }
    throw error
  }
  return api(config)
})

export interface ApiError {
  code: string
  message: string
  fields: Record<string, string>
}

export function toApiError(error: unknown): ApiError {
  if (axios.isAxiosError<{ error?: ApiError }>(error)) {
    if (error.response?.data?.error) return error.response.data.error
    if (!error.response) {
      return {
        code: 'network',
        message: 'We could not reach SecondServe. Check your connection and try again.',
        fields: {},
      }
    }
  }
  return { code: 'unknown', message: 'Something went wrong. Please try again.', fields: {} }
}
