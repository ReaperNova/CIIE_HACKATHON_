import { Clock, MapPin } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { FormError } from '@/components/FormError'
import { TextAreaField } from '@/components/TextAreaField'
import { Button } from '@/components/ui/button'
import { useCancelListing, useReleasePortions, useUpdatePickup } from '@/hooks/useListings'
import { toApiError } from '@/services/api'
import type { DonorListing } from '@/services/listings'
import { formatPortions } from '@/utils/portions'
import { formatTime } from '@/utils/time'

function statusOf(listing: DonorListing): { label: string; style: string } {
  const quiet = 'bg-muted text-muted-foreground'
  switch (listing.status) {
    case 'PENDING_AI':
      return {
        label: listing.ai_approval_status === 'NEEDS_REVIEW' ? 'Under review' : 'Being checked',
        style: 'bg-accent text-accent-foreground',
      }
    case 'ACTIVE':
      return { label: 'Active', style: 'bg-primary text-primary-foreground' }
    case 'AI_REJECTED':
      return { label: 'Not approved', style: 'bg-destructive/10 text-destructive' }
    case 'EXPIRED':
      return { label: 'Expired', style: quiet }
    case 'CANCELLED':
      return { label: 'Cancelled', style: quiet }
    case 'COMPLETED':
      return { label: 'Completed', style: quiet }
  }
}

function Inventory({ listing }: { listing: DonorListing }) {
  return (
    <table className="w-full text-left text-sm tabular-nums">
      <thead className="text-muted-foreground">
        <tr>
          <th className="py-1 font-normal">Portions</th>
          <th className="py-1 text-right font-normal">Left</th>
          <th className="py-1 text-right font-normal">Reserved</th>
          <th className="py-1 text-right font-normal">Collected</th>
        </tr>
      </thead>
      <tbody>
        {listing.allocations.map((allocation) => (
          <tr key={allocation.id} className="border-t">
            <th className="py-1.5 font-medium">
              {allocation.allocation_type === 'STUDENT' ? 'Students' : 'NGOs'}
            </th>
            <td className="text-right">{allocation.available_quantity}</td>
            <td className="text-right">{allocation.reserved_quantity}</td>
            <td className="text-right">{allocation.collected_quantity}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

type Mode = 'view' | 'edit' | 'release' | 'cancel'

export function DonorListingCard({ listing }: { listing: DonorListing }) {
  const [mode, setMode] = useState<Mode>('view')
  const cancel = useCancelListing()
  const update = useUpdatePickup()
  const release = useReleasePortions()
  const status = statusOf(listing)
  const error = cancel.error ?? update.error ?? release.error
  const studentsLeft =
    listing.allocations.find(({ allocation_type }) => allocation_type === 'STUDENT')
      ?.available_quantity ?? 0
  const close = () => setMode('view')

  function handleEdit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const instructions = String(new FormData(event.currentTarget).get('pickup_instructions'))
    update.mutate({ id: listing.id, instructions }, { onSuccess: close })
  }

  return (
    <li className="flex flex-col overflow-hidden rounded-2xl border bg-card">
      <img src={listing.image_url} alt="" className="h-40 w-full bg-muted object-cover" />
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-lg leading-snug font-semibold wrap-anywhere">{listing.food_name}</h3>
          <span className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${status.style}`}>
            {status.label}
          </span>
        </div>
        {listing.status === 'AI_REJECTED' && (
          <p className="text-sm text-destructive">
            {listing.ai_rejection_reason ?? 'The check gave no reason.'}
          </p>
        )}
        <p className="flex gap-2 text-sm text-muted-foreground">
          <Clock aria-hidden className="size-4 shrink-0 translate-y-0.5" />
          Collect before {formatTime(listing.pickup_deadline)}
        </p>
        <p className="flex gap-2 text-sm text-muted-foreground">
          <MapPin aria-hidden className="size-4 shrink-0 translate-y-0.5" />
          <span className="wrap-anywhere">
            {listing.pickup_instructions}, {listing.pickup_address}
          </span>
        </p>
        {listing.status !== 'AI_REJECTED' && <Inventory listing={listing} />}
        {error && <FormError message={toApiError(error).message} />}

        {mode === 'edit' && (
          <form onSubmit={handleEdit} className="space-y-3">
            <TextAreaField
              name="pickup_instructions"
              label="Where exactly to collect"
              defaultValue={listing.pickup_instructions}
              required
              maxLength={1000}
            />
            <div className="flex gap-2">
              <Button type="submit" size="lg" disabled={update.isPending}>
                Save
              </Button>
              <Button type="button" size="lg" variant="ghost" onClick={close}>
                Back
              </Button>
            </div>
          </form>
        )}
        {mode === 'release' && (
          <div className="space-y-3">
            <p className="text-sm">
              Move {formatPortions(studentsLeft)} from students to NGOs? Food that students have
              reserved stays with them. You cannot move portions back.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                size="lg"
                disabled={release.isPending}
                onClick={() => release.mutate(listing.id, { onSettled: close })}
              >
                Release to NGOs
              </Button>
              <Button size="lg" variant="ghost" onClick={close}>
                Back
              </Button>
            </div>
          </div>
        )}
        {mode === 'cancel' && (
          <div className="space-y-3">
            <p className="text-sm">
              Cancel this donation? All reservations are cancelled too, and this cannot be undone.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                size="lg"
                variant="destructive"
                disabled={cancel.isPending}
                onClick={() => cancel.mutate(listing.id, { onSettled: close })}
              >
                Cancel donation
              </Button>
              <Button size="lg" variant="ghost" onClick={close}>
                Keep it
              </Button>
            </div>
          </div>
        )}
        {mode === 'view' && (listing.status === 'ACTIVE' || listing.status === 'PENDING_AI') && (
          <div className="mt-auto flex flex-wrap gap-2 pt-1">
            <Button size="lg" variant="secondary" onClick={() => setMode('edit')}>
              Edit pickup point
            </Button>
            {listing.status === 'ACTIVE' && studentsLeft > 0 && (
              <Button size="lg" variant="secondary" onClick={() => setMode('release')}>
                Release to NGOs
              </Button>
            )}
            {listing.status === 'ACTIVE' && (
              <Button size="lg" variant="ghost" onClick={() => setMode('cancel')}>
                Cancel
              </Button>
            )}
          </div>
        )}
      </div>
    </li>
  )
}
