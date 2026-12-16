import { Link, Outlet } from 'react-router'

export function PublicLayout() {
  return (
    <div className="flex min-h-svh flex-col">
      <header className="border-b bg-secondary">
        <div className="mx-auto flex max-w-5xl items-center px-4 py-3">
          <Link to="/" className="flex items-center gap-2 text-lg font-semibold text-primary">
            <img src="/favicon.svg" alt="" className="size-8" />
            SecondServe
          </Link>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-10">
        <Outlet />
      </main>
    </div>
  )
}
