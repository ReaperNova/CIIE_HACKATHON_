import { Link } from 'react-router'
import { BackLink } from '@/components/BackLink'
import { FormError } from '@/components/FormError'
import { QueryState } from '@/components/QueryState'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { useMarkAllRead, useMarkRead, useNotifications } from '@/hooks/useNotifications'
import { toApiError } from '@/services/api'
import type { Role } from '@/services/auth'
import type { Notification } from '@/services/notifications'
import { homePath } from '@/utils/roles'
import { formatTime } from '@/utils/time'

const NEW_FOOD = ['NEW_FOOD_STUDENT', 'NEW_FOOD_NGO', 'STUDENT_ALLOCATION_RELEASED']

function destination({ listing_id, notification_type }: Notification, role: Role) {
  if (role === 'DONOR' || role === 'ADMIN') return homePath[role]
  return NEW_FOOD.includes(notification_type)
    ? `${homePath[role]}/food/${listing_id}`
    : `${homePath[role]}/claims`
}

export function NotificationsPage() {
  const { user } = useAuth()
  const query = useNotifications()
  const markRead = useMarkRead()
  const markAll = useMarkAllRead()
  if (!user) return null

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <BackLink to={homePath[user.role]}>Back</BackLink>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-semibold text-primary">Notifications</h1>
        {!!query.data?.unread_count && (
          <Button
            size="lg"
            variant="secondary"
            disabled={markAll.isPending}
            onClick={() => markAll.mutate()}
          >
            Mark all as read
          </Button>
        )}
      </div>
      {markAll.error && <FormError message={toApiError(markAll.error).message} />}
      <QueryState query={query} loading="Loading notifications…" />
      {query.data?.notifications.length === 0 && (
        <p className="rounded-2xl border border-dashed p-10 text-center text-muted-foreground">
          Nothing yet. We will tell you here when something happens.
        </p>
      )}
      <ul className="space-y-3">
        {query.data?.notifications.map((item) => (
          <li key={item.id}>
            <Link
              to={destination(item, user.role)}
              onClick={() => !item.is_read && markRead.mutate(item.id)}
              className={`block rounded-2xl border p-4 hover:border-primary ${item.is_read ? '' : 'bg-accent'}`}
            >
              <div className="flex items-start justify-between gap-3">
                <p className="font-semibold">{item.title}</p>
                {!item.is_read && (
                  <span className="shrink-0 text-sm font-medium text-primary">New</span>
                )}
              </div>
              <p className="mt-1 wrap-anywhere">{item.message}</p>
              <p className="mt-1 text-sm text-muted-foreground">{formatTime(item.created_at)}</p>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
