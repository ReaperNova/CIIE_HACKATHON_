import { useState, type FormEvent } from 'react'
import { ClaimBadge } from '@/components/ClaimBadge'
import { Field } from '@/components/Field'
import { FormError } from '@/components/FormError'
import { QueryState } from '@/components/QueryState'
import { ReportForm } from '@/components/ReportForm'
import { Button } from '@/components/ui/button'
import {
  useAcceptRequest,
  useCancelClaim,
  useCollectClaim,
  useIncomingClaims,
  useRejectRequest,
} from '@/hooks/useClaims'
import { toApiError } from '@/services/api'
import { isOpenClaim, type IncomingClaim } from '@/services/claims'
import { formatPortions } from '@/utils/portions'
import { formatTime } from '@/utils/time'

function Summary({ claim }: { claim: IncomingClaim }) {
  return (
    <div className="flex items-start justify-between gap-3">
      <div>
        <p className="font-semibold wrap-anywhere">
          {claim.claimer_name}{' '}
          <span className="font-normal text-muted-foreground">
            ({claim.claimer_role === 'NGO' ? 'NGO' : 'student'})
          </span>
        </p>
        <p className="text-sm text-muted-foreground wrap-anywhere">
          {formatPortions(claim.quantity)} of {claim.food_name}
        </p>
      </div>
      <ClaimBadge status={claim.status} />
    </div>
  )
}

function OpenClaim({ claim }: { claim: IncomingClaim }) {
  const [mode, setMode] = useState<'view' | 'collect' | 'cancel'>('view')
  const accept = useAcceptRequest()
  const reject = useRejectRequest()
  const cancel = useCancelClaim()
  const collect = useCollectClaim()
  const actions = [accept, reject, cancel, collect]
  const busy = actions.some((action) => action.isPending)
  const failed = actions.find((action) => action.error)?.error
  const error = failed ? toApiError(failed) : null

  function handleCollect(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const code = String(new FormData(event.currentTarget).get('pickup_code')).trim()
    collect.mutate({ id: claim.id, code })
  }

  return (
    <li className="space-y-4 rounded-2xl border bg-card p-5">
      <Summary claim={claim} />
      {error && <FormError message={error.fields.pickup_code ?? error.message} />}
      {claim.status === 'REQUESTED' && (
        <div className="flex gap-2">
          <Button size="lg" disabled={busy} onClick={() => accept.mutate(claim.id)}>
            Accept
          </Button>
          <Button size="lg" variant="ghost" disabled={busy} onClick={() => reject.mutate(claim.id)}>
            Reject
          </Button>
        </div>
      )}
      {claim.status === 'RESERVED' && mode === 'view' && (
        <div className="flex flex-wrap gap-2">
          <Button size="lg" onClick={() => setMode('collect')}>
            Mark collected
          </Button>
          <Button size="lg" variant="ghost" onClick={() => setMode('cancel')}>
            Cancel
          </Button>
        </div>
      )}
      {mode === 'collect' && (
        <form onSubmit={handleCollect} className="space-y-3">
          <Field
            name="pickup_code"
            label="Pickup code (optional)"
            hint="Ask for the code to confirm that this is the right person."
            required={false}
            maxLength={12}
            autoComplete="off"
            autoCapitalize="characters"
          />
          <div className="flex flex-wrap gap-2">
            <Button type="submit" size="lg" disabled={busy}>
              Confirm collection
            </Button>
            <Button type="button" size="lg" variant="ghost" onClick={() => setMode('view')}>
              Back
            </Button>
          </div>
        </form>
      )}
      {mode === 'cancel' && (
        <div className="space-y-3">
          <p className="text-sm">Cancel this reservation? The portions become available again.</p>
          <div className="flex flex-wrap gap-2">
            <Button
              size="lg"
              variant="destructive"
              disabled={busy}
              onClick={() => cancel.mutate(claim.id, { onSettled: () => setMode('view') })}
            >
              Cancel reservation
            </Button>
            <Button size="lg" variant="ghost" onClick={() => setMode('view')}>
              Keep it
            </Button>
          </div>
        </div>
      )}
    </li>
  )
}

export function IncomingClaims() {
  const query = useIncomingClaims()
  const open = query.data?.filter(isOpenClaim) ?? []
  const past = query.data?.filter((claim) => !isOpenClaim(claim)) ?? []
  if (query.data?.length === 0) return null

  return (
    <section className="space-y-4">
      <h2 className="text-xl font-semibold">Requests and reservations</h2>
      <QueryState query={query} loading="Loading reservations…" />
      {query.data && open.length === 0 && (
        <p className="text-muted-foreground">Nothing is waiting for you.</p>
      )}
      <ul className="grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {open.map((claim) => (
          <OpenClaim key={claim.id} claim={claim} />
        ))}
      </ul>
      {past.length > 0 && (
        <details>
          <summary className="cursor-pointer py-2 font-medium text-primary">
            Earlier reservations ({past.length})
          </summary>
          <ul className="mt-2 divide-y rounded-2xl border bg-card">
            {past.map((claim) => (
              <li key={claim.id} className="space-y-1 p-4">
                <Summary claim={claim} />
                <p className="text-sm text-muted-foreground">
                  {formatTime(claim.collected_at ?? claim.claimed_at)}
                </p>
                {(claim.status === 'COLLECTED' || claim.status === 'EXPIRED') && (
                  <ReportForm path={`/claims/${claim.id}`} label="Report a problem" />
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  )
}
