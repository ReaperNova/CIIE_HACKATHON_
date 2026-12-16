import { api } from '@/services/api'

export type ClaimStatus =
  'REQUESTED' | 'RESERVED' | 'COLLECTED' | 'REJECTED' | 'CANCELLED' | 'EXPIRED'

interface ClaimBase {
  id: string
  listing_id: string
  food_name: string
  quantity: number
  status: ClaimStatus
  pickup_deadline: string
  claimed_at: string
  collected_at: string | null
}

export interface MyClaim extends ClaimBase {
  image_url: string
  donor_name: string
  pickup_address: string
  pickup_instructions: string
  latitude: number
  longitude: number
  pickup_code: string | null
}

export interface IncomingClaim extends ClaimBase {
  claimer_name: string
  claimer_role: 'STUDENT' | 'NGO'
}

export const isOpenClaim = ({ status }: { status: ClaimStatus }) =>
  status === 'REQUESTED' || status === 'RESERVED'

export const getMyClaims = () => api.get<MyClaim[]>('/claims/my').then((response) => response.data)

export const getIncomingClaims = () =>
  api.get<IncomingClaim[]>('/claims/incoming').then((response) => response.data)

export const createClaim = (data: { listing_id: string; quantity: number }) =>
  api.post('/claims', data)

export const acceptRequest = (id: string) => api.post(`/claims/${id}/accept`)
export const rejectRequest = (id: string) => api.post(`/claims/${id}/reject`)
export const cancelClaim = (id: string) => api.post(`/claims/${id}/cancel`)

export const collectClaim = ({ id, code }: { id: string; code: string }) =>
  api.post(`/claims/${id}/collect`, { pickup_code: code || null })

/** `path` is the claim or listing that the report is about. */
export const sendReport = ({ path, reason }: { path: string; reason: string }) =>
  api.post(`${path}/report`, { reason })
