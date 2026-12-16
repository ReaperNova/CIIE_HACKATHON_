import { useState, type FormEvent } from 'react'
import { FormError } from '@/components/FormError'
import { QueryState } from '@/components/QueryState'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useSetUserStatus, useUsers } from '@/hooks/useAdmin'
import type { AdminUser } from '@/services/admin'
import { toApiError } from '@/services/api'
import { formatPortions } from '@/utils/portions'

function UserRow({ user }: { user: AdminUser }) {
  const setStatus = useSetUserStatus()
  const [confirming, setConfirming] = useState(false)
  const suspended = user.account_status === 'SUSPENDED'
  const isReceiver = user.role === 'STUDENT' || user.role === 'NGO'

  const change = () =>
    setStatus.mutate(
      { id: user.id, status: suspended ? 'ACTIVE' : 'SUSPENDED' },
      { onSettled: () => setConfirming(false) },
    )

  return (
    <li className="space-y-2 p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-medium wrap-anywhere">
            {user.organisation ?? user.name}{' '}
            <span className="font-normal text-muted-foreground">({user.role.toLowerCase()})</span>
          </p>
          <p className="text-sm text-muted-foreground wrap-anywhere">{user.email}</p>
        </div>
        {user.role !== 'ADMIN' && !confirming && (
          <Button
            variant={suspended ? 'secondary' : 'ghost'}
            size="lg"
            disabled={setStatus.isPending}
            onClick={suspended ? change : () => setConfirming(true)}
          >
            {suspended ? 'Restore account' : 'Suspend'}
          </Button>
        )}
      </div>
      {(isReceiver || user.open_reports > 0 || suspended) && (
        <p className="text-sm tabular-nums">
          {[
            suspended && 'Suspended',
            isReceiver && `${formatPortions(user.portions_claimed)} reserved or collected`,
            isReceiver && `${user.not_collected} not collected`,
            isReceiver && `${user.cancelled} cancelled`,
            `Open reports: ${user.open_reports}`,
          ]
            .filter(Boolean)
            .join(' · ')}
        </p>
      )}
      {setStatus.error && <FormError message={toApiError(setStatus.error).message} />}
      {confirming && (
        <div className="space-y-3">
          <p>
            Suspend {user.organisation ?? user.name}? They cannot log in until you restore them.
          </p>
          <div className="flex gap-2">
            <Button size="lg" variant="destructive" disabled={setStatus.isPending} onClick={change}>
              Suspend
            </Button>
            <Button size="lg" variant="ghost" onClick={() => setConfirming(false)}>
              Back
            </Button>
          </div>
        </div>
      )}
    </li>
  )
}

export function UsersPage() {
  const [search, setSearch] = useState('')
  const query = useUsers(search)

  function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSearch(String(new FormData(event.currentTarget).get('search')).trim())
  }

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-semibold text-primary">Users</h1>
      <form onSubmit={handleSearch} role="search" className="flex max-w-md gap-2">
        <Input
          name="search"
          type="search"
          aria-label="Search by name, email or organisation"
          placeholder="Name, email or organisation"
          className="h-11"
        />
        <Button type="submit" size="lg" className="h-11">
          Search
        </Button>
      </form>
      <QueryState query={query} loading="Loading users…" />
      {query.data?.length === 0 && <p className="text-muted-foreground">No users match.</p>}
      {!!query.data?.length && (
        <ul className="divide-y rounded-2xl border bg-card">
          {query.data.map((user) => (
            <UserRow key={user.id} user={user} />
          ))}
        </ul>
      )}
    </div>
  )
}
