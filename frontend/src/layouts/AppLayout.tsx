import { LogOut } from 'lucide-react'
import { Link, Outlet } from 'react-router'
import { NotificationBell } from '@/components/NotificationBell'
import { Button, buttonVariants } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { homePath } from '@/utils/roles'

export function AppLayout() {
  const { user, loading, logout } = useAuth()

  return (
    <div className="flex min-h-svh flex-col">
      <header className="border-b bg-secondary">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
          <Link
            to={user ? homePath[user.role] : '/'}
            className="flex items-center gap-2 text-lg font-semibold text-primary"
          >
            <img src="/favicon.svg" alt="" className="size-8" />
            SecondServe
          </Link>
          {user ? (
            <div className="flex items-center gap-2">
              <NotificationBell />
              <Button variant="ghost" size="lg" onClick={logout}>
                <LogOut aria-hidden />
                Log out
              </Button>
            </div>
          ) : (
            !loading && (
              <Link to="/login" className={buttonVariants({ variant: 'ghost', size: 'lg' })}>
                Log in
              </Link>
            )
          )}
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:py-12">
        <Outlet />
      </main>
    </div>
  )
}
