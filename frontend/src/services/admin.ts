import { api } from '@/services/api'

export interface NGOReview {
  id: string
  organisation_name: string
  registration_number: string
  authorised_representative: string
  address: string
  created_at: string
  user: { name: string; email: string }
}

export type NGODecision = 'VERIFIED' | 'REJECTED'

export const getPendingNGOs = () =>
  api.get<NGOReview[]>('/admin/ngos/pending').then((response) => response.data)

export const decideNGO = (id: string, status: NGODecision) =>
  api.patch(`/admin/ngos/${id}/verify`, { status })
