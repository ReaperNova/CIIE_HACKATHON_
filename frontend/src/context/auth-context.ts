import { createContext } from 'react'
import type { Credentials, Registration, User } from '@/services/auth'

export interface Auth {
  user: User | null
  /** True while a saved session is being checked. */
  loading: boolean
  /** The saved session could not be checked, for example because the server is down. */
  error: unknown
  retry: () => void
  login: (data: Credentials) => Promise<User>
  register: (data: Registration) => Promise<User>
  logout: () => void
}

export const AuthContext = createContext<Auth | null>(null)
