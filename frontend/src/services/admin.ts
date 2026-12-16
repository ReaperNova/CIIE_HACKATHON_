import { api } from '@/services/api'
import type { Role } from '@/services/auth'
import type { Allocation, ListingStatus } from '@/services/listings'

export interface NGOReview {
  id: string
  organisation_name: string
  registration_number: string
  authorised_representative: string
  address: string
  created_at: string
  user: { name: string; email: string }
}

export interface AdminListing {
  id: string
  donor_name: string
  food_name: string
  description: string | null
  image_url: string
  prepared_at: string
  pickup_deadline: string
  status: ListingStatus
  ai_review_note: string | null
  allocations: Allocation[]
}

interface Person {
  id: string
  name: string
  email: string
  role: Role
}

export interface AdminUser extends Person {
  account_status: 'ACTIVE' | 'SUSPENDED'
  organisation: string | null
  portions_claimed: number
  not_collected: number
  cancelled: number
  open_reports: number
}

export interface Report {
  id: string
  reported_user: Person
  reporter: Person
  food_name: string | null
  reason: string
  created_at: string
}

export interface Decision<Status extends string> {
  id: string
  status: Status
}

const get = <Data>(path: string, params?: object) =>
  api.get<Data>(`/admin/${path}`, { params }).then((response) => response.data)

export const getPendingNGOs = () => get<NGOReview[]>('ngos/pending')
export const getReviewQueue = () => get<AdminListing[]>('listings/review')
export const getAllDonations = () => get<AdminListing[]>('listings')
export const getReports = () => get<Report[]>('reports')
export const getUsers = (search: string) => get<AdminUser[]>('users', { search })

export const decideNGO = ({ id, status }: Decision<'VERIFIED' | 'REJECTED'>) =>
  api.patch(`/admin/ngos/${id}/verify`, { status })

export const reviewDonation = ({
  id,
  ...review
}: Decision<'APPROVED' | 'REJECTED'> & { reason?: string }) =>
  api.patch(`/admin/listings/${id}/review`, review)

export const decideReport = ({ id, status }: Decision<'RESOLVED' | 'DISMISSED'>) =>
  api.patch(`/admin/reports/${id}`, { status })

export const setUserStatus = ({ id, status }: Decision<'ACTIVE' | 'SUSPENDED'>) =>
  api.patch(`/admin/users/${id}/status`, { status })
