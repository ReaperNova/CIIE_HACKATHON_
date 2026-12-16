import { api } from '@/services/api'

export interface Health {
  status: 'ok' | 'degraded'
  database: 'ok' | 'unavailable'
}

export async function getHealth(): Promise<Health> {
  const { data } = await api.get<Health>('/health', {
    // 503 still carries a health report, so it is not a network failure.
    validateStatus: (status) => status === 200 || status === 503,
  })
  return data
}
