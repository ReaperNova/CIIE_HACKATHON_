import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { Field } from '@/components/Field'
import { FormError } from '@/components/FormError'
import { Button, buttonVariants } from '@/components/ui/button'
import { useCreateClaim } from '@/hooks/useClaims'
import { toApiError } from '@/services/api'
import type { NearbyListingDetail } from '@/services/listings'

interface ClaimFormProps {
  food: NearbyListingDetail
  isNGO: boolean
  claimsPath: string
}

/** Students reserve at once. NGOs send a request that the donor answers. */
export function ClaimForm({ food, isNGO, claimsPath }: ClaimFormProps) {
  const navigate = useNavigate()
  const create = useCreateClaim()
  const [quantity, setQuantity] = useState('1')
  const error = create.error ? toApiError(create.error) : null

  if (food.request_open || food.claimable_quantity === 0) {
    const message = food.request_open
      ? 'You have asked for this food. The donor has not answered yet.'
      : food.available_quantity > 0
        ? 'You have reserved as much of this food as one student can.'
        : null
    return (
      <div className="space-y-3">
        {error && <FormError message={error.message} />}
        {message && (
          <>
            <p>{message}</p>
            <Link to={claimsPath} className={buttonVariants({ size: 'lg' })}>
              {isNGO ? 'See your requests' : 'See your reservations'}
            </Link>
          </>
        )}
      </div>
    )
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    create.mutate(
      { listing_id: food.id, quantity: Number(quantity) },
      { onSuccess: () => navigate(claimsPath) },
    )
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl border bg-card p-5">
      <Field
        name="quantity"
        label="Portions"
        type="number"
        inputMode="numeric"
        min={1}
        max={food.claimable_quantity}
        value={quantity}
        onChange={(event) => setQuantity(event.target.value)}
        hint={
          isNGO
            ? `Up to ${food.claimable_quantity}. The donor confirms your request first.`
            : `You can reserve up to ${food.claimable_quantity}.`
        }
        error={error?.fields.quantity}
      />
      {error && <FormError message={error.message} />}
      <Button type="submit" size="lg" className="w-full" disabled={create.isPending}>
        {isNGO ? 'Send request' : 'Reserve'}
      </Button>
      <p className="text-sm text-muted-foreground">
        {isNGO ? 'For community distribution only. ' : 'For you to eat. '}
        Reselling is not allowed.
      </p>
    </form>
  )
}
