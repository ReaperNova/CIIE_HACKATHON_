import { api } from '@/services/api'

export interface Notification {
  id: string
  listing_id: string | null
  notification_type: string
  title: string
  message: string
  is_read: boolean
  created_at: string
}

export interface NotificationFeed {
  unread_count: number
  poll_seconds: number
  notifications: Notification[]
}

export const getNotifications = () =>
  api.get<NotificationFeed>('/notifications').then((response) => response.data)

export const markRead = (id: string) => api.patch(`/notifications/${id}/read`)

export const markAllRead = () => api.patch('/notifications/read-all')
