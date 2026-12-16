import { Clock, MapPin } from 'lucide-react'
import { useState } from 'react'
import { BackLink } from '@/components/BackLink'
import { ClaimBadge } from '@/components/ClaimBadge'
import { FormError } from '@/components/FormError'
import { QueryState } from '@/components/QueryState'
import { ReportForm } from '@/components/ReportForm'
import { Button, buttonVariants } from '@/components/ui/button'
import { useCancelClaim, useMyClaims } from '@/hooks/useClaims'
import { toApiError } from '@/services/api'
import { isOpenClaim, type MyClaim } from '@/services/claims'
import { formatPortions } from '@/utils/portions'
import { formatTime } from '@/utils/time'

function OpenClaim({ claim }: { claim: MyClaim }) {
  const cancel = useCancelClaim()
  const [confirming, setConfirming] = useState(false)
  const directions = `https://www.openstreetmap.org/directions?to=${claim.latitude}%2C${claim.longitude}`

  return (
    <li className="space-y-4 rounded-2xl border bg-card p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-lg leading-snug font-semibold wrap-anywhere">{claim.food_name}</h3>
          <p className="text-muted-foreground wrap-anywhere">
            {formatPortions(claim.quantity)} from {claim.donor_name}
          </p>
        </div>
        <ClaimBadge status={claim.status} />
      </div>

      {claim.pickup_code && (
        <div className="rounded-xl bg-accent p-4 text-center text-accent-foreground">
          <p className="text-sm">Show this code when you collect</p>
          <p className="mt-1 font-mono text-3xl font-semibold tracking-widest">
            {claim.pickup_code}
          </p>
        </div>
      )}
      <p className="flex gap-2">
        <Clock aria-hidden className="size-4 shrink-0 translate-y-1 text-muted-foreground" />
        Collect before {formatTime(claim.pickup_deadline)}
      </p>
      <p className="flex gap-2">
        <MapPin aria-hidden className="size-4 shrink-0 translate-y-1 text-muted-foreground" />
        <span className="wrap-anywhere">
          <span className="font-medium whitespace-pre-line">{claim.pickup_instructions}</span>
          <br />
          {claim.pickup_address}
        </span>
      </p>

      {cancel.error && <FormError message={toApiError(cancel.error).message} />}
      {confirming ? (
        <div className="space-y-3">
          <p>
            {claim.status === 'REQUESTED'
              ? 'Withdraw this request?'
              : 'Cancel this reservation? Someone else can then take the food.'}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              size="lg"
              variant="destructive"
              disabled={cancel.isPending}
              onClick={() => cancel.mutate(claim.id, { onSettled: () => setConfirming(false) })}
            >
              {claim.status === 'REQUESTED' ? 'Withdraw request' : 'Cancel reservation'}
            </Button>
            <Button size="lg" variant="ghost" onClick={() => setConfirming(false)}>
              Keep it
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          {claim.status === 'RESERVED' && (
            <a
              href={directions}
              target="_blank"
              rel="noreferrer"
              className={buttonVariants({ size: 'lg', variant: 'secondary' })}
            >
              Directions
            </a>
          )}
          <Button size="lg" variant="ghost" onClick={() => setConfirming(true)}>
            Cancel
          </Button>
        </div>
      )}
      <ReportForm path={`/claims/${claim.id}`} label="Report a problem" />
    </li>
  )
}

export function ClaimsPage({ home }: { home: string }) {
  const query = useMyClaims()
  const open = query.data?.filter(isOpenClaim) ?? []
  const past = query.data?.filter((claim) => !isOpenClaim(claim)) ?? []

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <BackLink to={home}>All nearby food</BackLink>
      <h1 className="text-3xl font-semibold text-primary">Your reservations</h1>
      <QueryState query={query} loading="Loading your reservations…" />
      {query.data && open.length === 0 && (
        <p className="rounded-2xl border border-dashed p-10 text-center text-muted-foreground">
          You have no food to collect right now.
        </p>
      )}
      <ul className="space-y-4">
        {open.map((claim) => (
          <OpenClaim key={claim.id} claim={claim} />
        ))}
      </ul>
      {past.length > 0 && (
        <section>
          <h2 className="mb-3 text-xl font-semibold">History</h2>
          <ul className="divide-y rounded-2xl border bg-card">
            {past.map((claim) => (
              <li key={claim.id} className="space-y-1 p-4">
                <div className="flex items-start justify-between gap-3">
                  <p className="font-medium wrap-anywhere">{claim.food_name}</p>
                  <ClaimBadge status={claim.status} />
                </div>
                <p className="text-sm text-muted-foreground wrap-anywhere">
                  {formatPortions(claim.quantity)} · {claim.donor_name} ·{' '}
                  {formatTime(claim.collected_at ?? claim.claimed_at)}
                </p>
                {(claim.status === 'COLLECTED' || claim.status === 'EXPIRED') && (
                  <ReportForm path={`/claims/${claim.id}`} label="Report a problem" />
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
