import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { BackLink } from '@/components/BackLink'
import { Field } from '@/components/Field'
import { FormError } from '@/components/FormError'
import type { Coordinates } from '@/components/LocationMap'
import { LocationPicker } from '@/components/LocationPicker'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { useUpdateLocation } from '@/hooks/useUpdateLocation'
import { toApiError } from '@/services/api'

export function LocationPage({ home }: { home: string }) {
  const navigate = useNavigate()
  const { user } = useAuth()
  const update = useUpdateLocation()
  const saved = user?.student_profile ?? user?.ngo_profile
  const [place, setPlace] = useState<Coordinates | null>(saved ?? null)
  const error = update.error ? toApiError(update.error) : null

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!place) return
    const address = String(new FormData(event.currentTarget).get('address'))
    update.mutate(
      { latitude: place.latitude, longitude: place.longitude, address },
      { onSuccess: () => navigate(home) },
    )
  }

  return (
    <div className="mx-auto max-w-lg space-y-4">
      <BackLink to={home}>Back</BackLink>
      <form onSubmit={handleSubmit} className="space-y-5 rounded-2xl border bg-card p-6 sm:p-8">
        <h1 className="text-2xl font-semibold">Change your location</h1>
        <LocationPicker
          label="We look for food around this point"
          value={place}
          onChange={setPlace}
          error={error?.fields.latitude ?? error?.fields.longitude}
        />
        <Field
          name="address"
          label="Address"
          autoComplete="street-address"
          maxLength={500}
          defaultValue={saved?.address}
          error={error?.fields.address}
        />
        {error && <FormError message={error.message} />}
        <Button type="submit" size="lg" className="w-full" disabled={update.isPending}>
          {update.isPending ? 'Saving…' : 'Save location'}
        </Button>
      </form>
    </div>
  )
}
