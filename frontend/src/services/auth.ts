import { api } from '@/services/api'
import type { Tokens } from '@/services/tokens'

export type Role = 'DONOR' | 'STUDENT' | 'NGO' | 'ADMIN'

export interface Location {
  latitude: number
  longitude: number
  address: string
}

export interface User {
  id: string
  name: string
  email: string
  role: Role
  donor_profile: { organisation_name: string; contact_information: string } | null
  student_profile: ({ college_name: string } & Location) | null
  ngo_profile:
    | ({
        organisation_name: string
        registration_number: string
        verification_status: 'PENDING' | 'VERIFIED' | 'REJECTED'
        authorised_representative: string
      } & Location)
    | null
}

interface AuthResponse extends Tokens {
  user: User
}

export interface Credentials {
  email: string
  password: string
}

export type Registration = Credentials & { role: Role; name: string } & Record<string, unknown>

export const login = (data: Credentials) =>
  api.post<AuthResponse>('/auth/login', data).then((response) => response.data)

export const register = (data: Registration) =>
  api.post<AuthResponse>('/auth/register', data).then((response) => response.data)

export const updateLocation = (location: Location) =>
  api.put<User>('/location', location).then((response) => response.data)

export const getMe = () => api.get<User>('/auth/me').then((response) => response.data)
