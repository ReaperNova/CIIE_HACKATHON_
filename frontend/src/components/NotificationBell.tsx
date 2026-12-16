import { Bell } from 'lucide-react'
import { Link } from 'react-router'
import { buttonVariants } from '@/components/ui/button'
import { useNotifications } from '@/hooks/useNotifications'

export function NotificationBell() {
  const unread = useNotifications().data?.unread_count ?? 0
  return (
    <Link
      to="/notifications"
      aria-label={unread ? `Notifications, ${unread} unread` : 'Notifications'}
      className={buttonVariants({ variant: 'ghost', size: 'icon-lg', className: 'relative' })}
    >
      <Bell aria-hidden className="size-5" />
      {unread > 0 && (
        <span
          aria-hidden
          className="absolute -top-1 -right-1 min-w-5 rounded-full bg-primary px-1 text-center text-xs leading-5 font-semibold text-primary-foreground"
        >
          {unread > 9 ? '9+' : unread}
        </span>
      )}
    </Link>
  )
}
