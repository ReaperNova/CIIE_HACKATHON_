import { CircleAlert, CircleCheck, LoaderCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { useHealth } from '@/hooks/useHealth'

type State = 'checking' | 'ok' | 'down' | 'unknown'

const LABELS: Record<State, string> = {
  checking: 'Checking',
  ok: 'Healthy',
  down: 'Unavailable',
  unknown: 'Unknown',
}

function StatusRow({ name, state }: { name: string; state: State }) {
  const Icon = state === 'checking' ? LoaderCircle : state === 'ok' ? CircleCheck : CircleAlert
  const color =
    state === 'ok'
      ? 'text-primary'
      : state === 'down'
        ? 'text-destructive'
        : 'text-muted-foreground'
  return (
    <li className="flex items-center justify-between rounded-lg bg-muted px-4 py-3">
      <span className="font-medium">{name}</span>
      <span className={`flex items-center gap-2 ${color}`}>
        <Icon aria-hidden className={`size-5 ${state === 'checking' ? 'animate-spin' : ''}`} />
        {LABELS[state]}
      </span>
    </li>
  )
}

/** Phase 1 placeholder. The landing page replaces it in Phase 2. */
export function StatusPage() {
  const { data, isFetching, refetch } = useHealth()
  const api: State = isFetching ? 'checking' : data ? 'ok' : 'down'
  const database: State = isFetching
    ? 'checking'
    : !data
      ? 'unknown'
      : data.database === 'ok'
        ? 'ok'
        : 'down'

  return (
    <Card className="mx-auto max-w-md">
      <CardHeader>
        <CardTitle>
          <h1 className="text-xl">System status</h1>
        </CardTitle>
        <CardDescription>Give surplus food a second chance.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <ul className="space-y-2" aria-live="polite">
          <StatusRow name="API" state={api} />
          <StatusRow name="Database" state={database} />
        </ul>
        <Button className="w-full" size="lg" disabled={isFetching} onClick={() => refetch()}>
          Check again
        </Button>
      </CardContent>
    </Card>
  )
}
