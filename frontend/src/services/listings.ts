import { api } from '@/services/api'

export type ListingStatus =
  'PENDING_AI' | 'ACTIVE' | 'AI_REJECTED' | 'EXPIRED' | 'CANCELLED' | 'COMPLETED'

export interface Allocation {
  id: string
  allocation_type: 'STUDENT' | 'NGO'
  allocated_quantity: number
  available_quantity: number
  reserved_quantity: number
  collected_quantity: number
}

export interface DonorListing {
  id: string
  food_name: string
  description: string | null
  image_url: string
  prepared_at: string
  pickup_deadline: string
  pickup_address: string
  pickup_instructions: string
  total_quantity: number
  status: ListingStatus
  ai_approval_status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'NEEDS_REVIEW'
  ai_rejection_reason: string | null
  allocations: Allocation[]
}

export const getMyListings = () =>
  api.get<DonorListing[]>('/listings').then((response) => response.data)

export const createListing = (form: FormData) =>
  // Photos can take a while on a slow phone connection.
  api.post<DonorListing>('/listings', form, { timeout: 60_000 }).then((response) => response.data)

export const cancelListing = (id: string) =>
  api.delete<DonorListing>(`/listings/${id}`).then((response) => response.data)

export const releaseStudentPortions = (id: string) =>
  api
    .post<DonorListing>(`/listings/${id}/release-student-allocation`)
    .then((response) => response.data)

export const updatePickupInstructions = (id: string, pickup_instructions: string) =>
  api
    .patch<DonorListing>(`/listings/${id}`, { pickup_instructions })
    .then((response) => response.data)

export interface NearbyListing {
  id: string
  donor_name: string
  food_name: string
  description: string | null
  image_url: string
  prepared_at: string
  pickup_deadline: string
  pickup_address: string
  pickup_instructions: string
  latitude: number
  longitude: number
  available_quantity: number
  distance_km: number
}

export interface NearbyListingDetail extends NearbyListing {
  claimable_quantity: number
  request_open: boolean
}

export const getNearby = () =>
  api
    .get<{ radius_km: number; listings: NearbyListing[] }>('/listings/nearby')
    .then((response) => response.data)

export const getNearbyListing = (id: string) =>
  api.get<NearbyListingDetail>(`/listings/${id}`).then((response) => response.data)
