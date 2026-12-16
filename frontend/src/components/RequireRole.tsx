import { Navigate, Outlet, useLocation } from 'react-router'
import { FormError } from '@/components/FormError'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { toApiError } from '@/services/api'
import type { Role } from '@/services/auth'
import { homePath } from '@/utils/roles'

/** Any signed-in user when no role is given. Convenience only. The backend checks the role again on every request. */
export function RequireRole({ role }: { role?: Role }) {
  const { user, loading, error, retry } = useAuth()
  const location = useLocation()

  if (loading) {
    return <p className="py-20 text-center text-muted-foreground">Loading your account…</p>
  }
  if (error) {
    return (
      <div className="mx-auto max-w-md space-y-4">
        <FormError message={toApiError(error).message} />
        <Button size="lg" className="w-full" onClick={retry}>
          Try again
        </Button>
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (role && user.role !== role) return <Navigate to={homePath[user.role]} replace />
  return <Outlet />
}
