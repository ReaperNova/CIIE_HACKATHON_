import { Building2, GraduationCap, Soup, type LucideIcon } from 'lucide-react'
import type { Role } from '@/services/auth'

export const homePath: Record<Role, string> = {
  DONOR: '/donor',
  STUDENT: '/student',
  NGO: '/ngo',
  ADMIN: '/admin',
}

export interface RoleOption {
  role: Exclude<Role, 'ADMIN'>
  slug: string
  title: string
  description: string
  cta: string
  icon: LucideIcon
}

export const roleOptions: RoleOption[] = [
  {
    role: 'DONOR',
    slug: 'donor',
    title: 'Donor',
    description: 'Have surplus food? Share it with nearby students and organizations.',
    cta: 'Continue as Donor',
    icon: Soup,
  },
  {
    role: 'NGO',
    slug: 'ngo',
    title: 'Receiver – NGO',
    description: 'Collect surplus food in bulk and distribute it to communities.',
    cta: 'Continue as NGO',
    icon: Building2,
  },
  {
    role: 'STUDENT',
    slug: 'student',
    title: 'Receiver – Student',
    description: 'Discover and collect free surplus food available near you.',
    cta: 'Continue as Student',
    icon: GraduationCap,
  },
]
