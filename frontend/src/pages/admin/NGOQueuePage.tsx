import { useState } from 'react'
import { FormError } from '@/components/FormError'
import { QueryState } from '@/components/QueryState'
import { Button } from '@/components/ui/button'
import { useDecideNGO, usePendingNGOs } from '@/hooks/useAdmin'
import type { NGOReview } from '@/services/admin'
import { toApiError } from '@/services/api'
import { formatTime } from '@/utils/time'

function NGOCard({ ngo }: { ngo: NGOReview }) {
  const decide = useDecideNGO()
  const [rejecting, setRejecting] = useState(false)
  const details = [
    ['Registration number', ngo.registration_number],
    ['Representative', ngo.authorised_representative],
    ['Address', ngo.address],
    ['Account', `${ngo.user.name}, ${ngo.user.email}`],
    ['Registered', formatTime(ngo.created_at)],
  ]

  return (
    <li className="space-y-4 rounded-2xl border bg-card p-6">
      <h2 className="text-lg font-semibold wrap-anywhere">{ngo.organisation_name}</h2>
      <dl className="grid gap-3 sm:grid-cols-2">
        {details.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-muted-foreground">{label}</dt>
            <dd className="wrap-anywhere">{value}</dd>
          </div>
        ))}
      </dl>
      {decide.error && <FormError message={toApiError(decide.error).message} />}
      {rejecting ? (
        <div className="space-y-3">
          <p>Reject {ngo.organisation_name}? It will not be able to collect in bulk.</p>
          <div className="flex gap-2">
            <Button
              size="lg"
              variant="destructive"
              disabled={decide.isPending}
              onClick={() => decide.mutate({ id: ngo.id, status: 'REJECTED' })}
            >
              Reject
            </Button>
            <Button size="lg" variant="ghost" onClick={() => setRejecting(false)}>
              Back
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex gap-2">
          <Button
            size="lg"
            disabled={decide.isPending}
            onClick={() => decide.mutate({ id: ngo.id, status: 'VERIFIED' })}
          >
            Approve
          </Button>
          <Button size="lg" variant="ghost" onClick={() => setRejecting(true)}>
            Reject
          </Button>
        </div>
      )}
    </li>
  )
}

export function NGOQueuePage() {
  const query = usePendingNGOs()
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold text-primary">NGO approvals</h1>
        <p className="mt-1 text-muted-foreground">
          Check each organisation before it can collect in bulk.
        </p>
      </div>
      <QueryState query={query} loading="Loading organisations…" />
      {query.data?.length === 0 && (
        <p className="rounded-2xl border border-dashed p-10 text-center text-muted-foreground">
          No organisations are waiting.
        </p>
      )}
      <ul className="grid gap-4">
        {query.data?.map((ngo) => (
          <NGOCard key={ngo.id} ngo={ngo} />
        ))}
      </ul>
    </div>
  )
}
