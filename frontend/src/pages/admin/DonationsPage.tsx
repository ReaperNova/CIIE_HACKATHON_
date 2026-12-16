import { useState, type FormEvent } from 'react'
import { FormError } from '@/components/FormError'
import { QueryState } from '@/components/QueryState'
import { TextAreaField } from '@/components/TextAreaField'
import { Button } from '@/components/ui/button'
import { useAllDonations, useReviewQueue, useReviewDonation } from '@/hooks/useAdmin'
import type { AdminListing } from '@/services/admin'
import { toApiError } from '@/services/api'
import type { ListingStatus } from '@/services/listings'
import { formatPortions } from '@/utils/portions'
import { formatTime } from '@/utils/time'

const statusLabels: Record<ListingStatus, string> = {
  PENDING_AI: 'Being checked',
  ACTIVE: 'Active',
  AI_REJECTED: 'Not approved',
  EXPIRED: 'Expired',
  CANCELLED: 'Cancelled',
  COMPLETED: 'Completed',
}

function ReviewCard({ listing }: { listing: AdminListing }) {
  const review = useReviewDonation()
  const [rejecting, setRejecting] = useState(false)

  function handleReject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const reason = String(new FormData(event.currentTarget).get('reason'))
    review.mutate({ id: listing.id, status: 'REJECTED', reason })
  }

  return (
    <li className="grid gap-5 rounded-2xl border bg-card p-5 sm:grid-cols-[16rem_1fr]">
      <a href={listing.image_url} target="_blank" rel="noreferrer">
        <img
          src={listing.image_url}
          alt={`Photo of ${listing.food_name}. Opens full size.`}
          className="aspect-4/3 w-full rounded-xl bg-muted object-cover"
        />
      </a>
      <div className="space-y-3">
        <div>
          <h3 className="text-lg font-semibold wrap-anywhere">{listing.food_name}</h3>
          <p className="text-muted-foreground wrap-anywhere">{listing.donor_name}</p>
        </div>
        <p className="whitespace-pre-line wrap-anywhere">
          {listing.description ?? 'The donor gave no description.'}
        </p>
        <p className="text-sm text-muted-foreground">
          Prepared {formatTime(listing.prepared_at)} · Collect before{' '}
          {formatTime(listing.pickup_deadline)}
        </p>
        {listing.ai_review_note && (
          <p className="rounded-lg bg-accent px-4 py-3 text-sm text-accent-foreground">
            {listing.ai_review_note}
          </p>
        )}
        {review.error && <FormError message={toApiError(review.error).message} />}
        {rejecting ? (
          <form onSubmit={handleReject} className="space-y-3">
            <TextAreaField
              name="reason"
              label="Reason (the donor sees this)"
              required
              maxLength={500}
            />
            <div className="flex gap-2">
              <Button type="submit" size="lg" variant="destructive" disabled={review.isPending}>
                Reject
              </Button>
              <Button type="button" size="lg" variant="ghost" onClick={() => setRejecting(false)}>
                Back
              </Button>
            </div>
          </form>
        ) : (
          <div className="flex gap-2">
            <Button
              size="lg"
              disabled={review.isPending}
              onClick={() => review.mutate({ id: listing.id, status: 'APPROVED' })}
            >
              Approve
            </Button>
            <Button size="lg" variant="ghost" onClick={() => setRejecting(true)}>
              Reject
            </Button>
          </div>
        )}
      </div>
    </li>
  )
}

function DonationRow({ listing }: { listing: AdminListing }) {
  const published = listing.status !== 'PENDING_AI' && listing.status !== 'AI_REJECTED'
  const sum = (
    key: 'allocated_quantity' | 'available_quantity' | 'reserved_quantity' | 'collected_quantity',
  ) => listing.allocations.reduce((total, allocation) => total + allocation[key], 0)
  return (
    <li className="space-y-1 p-4">
      <div className="flex items-start justify-between gap-3">
        <p className="font-medium wrap-anywhere">
          {listing.food_name}{' '}
          <span className="font-normal text-muted-foreground">from {listing.donor_name}</span>
        </p>
        <span className="shrink-0 text-sm font-medium">{statusLabels[listing.status]}</span>
      </div>
      <p className="text-sm text-muted-foreground tabular-nums">
        {published
          ? `${sum('available_quantity')} left · ${sum('reserved_quantity')} reserved · ${sum('collected_quantity')} collected`
          : formatPortions(sum('allocated_quantity'))}{' '}
        · Collect before {formatTime(listing.pickup_deadline)}
      </p>
    </li>
  )
}

export function DonationsPage() {
  const queue = useReviewQueue()
  const all = useAllDonations()
  return (
    <div className="space-y-10">
      <section className="space-y-4">
        <div>
          <h1 className="text-3xl font-semibold text-primary">Donations to review</h1>
          <p className="mt-1 text-muted-foreground">
            The automatic check could not decide on these. Look at the photo before you approve.
          </p>
        </div>
        <QueryState query={queue} loading="Loading donations…" />
        {queue.data?.length === 0 && (
          <p className="rounded-2xl border border-dashed p-10 text-center text-muted-foreground">
            No donations are waiting.
          </p>
        )}
        <ul className="grid gap-4">
          {queue.data?.map((listing) => (
            <ReviewCard key={listing.id} listing={listing} />
          ))}
        </ul>
      </section>
      <section className="space-y-4">
        <h2 className="text-xl font-semibold">Latest donations</h2>
        <QueryState query={all} loading="Loading donations…" />
        {all.data?.length === 0 && <p className="text-muted-foreground">There are none yet.</p>}
        {!!all.data?.length && (
          <ul className="divide-y rounded-2xl border bg-card">
            {all.data.map((listing) => (
              <DonationRow key={listing.id} listing={listing} />
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
