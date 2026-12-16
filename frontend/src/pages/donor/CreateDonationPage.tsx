import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { Field } from '@/components/Field'
import { FormError } from '@/components/FormError'
import type { Coordinates } from '@/components/LocationMap'
import { LocationPicker } from '@/components/LocationPicker'
import { PhotoField } from '@/components/PhotoField'
import { TextAreaField } from '@/components/TextAreaField'
import { Button } from '@/components/ui/button'
import { useCreateListing } from '@/hooks/useListings'
import { toApiError } from '@/services/api'
import { fromInputTime, toInputTime } from '@/utils/time'

export function CreateDonationPage() {
  const navigate = useNavigate()
  const create = useCreateListing()
  const [location, setLocation] = useState<Coordinates | null>(null)
  const [locationMissing, setLocationMissing] = useState(false)
  const [total, setTotal] = useState('')
  const [students, setStudents] = useState('')
  const [openedAt] = useState(() => toInputTime(new Date()))

  const error = create.error ? toApiError(create.error) : null
  const fields = error?.fields ?? {}
  const ngoPortions = Number(total) - Number(students)
  const splitKnown = total !== '' && students !== '' && ngoPortions >= 0

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLocationMissing(!location)
    if (!location) return
    const form = new FormData(event.currentTarget)
    form.set('ngo_quantity', String(ngoPortions))
    form.set('prepared_at', fromInputTime(String(form.get('prepared_at'))))
    form.set('pickup_deadline', fromInputTime(String(form.get('pickup_deadline'))))
    form.set('latitude', String(location.latitude))
    form.set('longitude', String(location.longitude))
    create.mutate(form, { onSuccess: () => navigate('/donor') })
  }

  return (
    <div className="mx-auto max-w-lg rounded-2xl border bg-card p-6 sm:p-8">
      <h1 className="text-2xl font-semibold">Donate food</h1>
      <form onSubmit={handleSubmit} className="mt-6 space-y-5">
        <PhotoField error={fields.photo} />
        <Field
          name="food_name"
          label="Food name"
          placeholder="Paneer Thali"
          maxLength={200}
          error={fields.food_name}
        />
        <TextAreaField
          name="description"
          label="Description (optional)"
          maxLength={2000}
          error={fields.description}
        />

        <div className="grid grid-cols-2 gap-4">
          <Field
            name="total_quantity"
            label="Total portions"
            type="number"
            inputMode="numeric"
            min={1}
            max={100_000}
            value={total}
            onChange={(event) => setTotal(event.target.value)}
            error={fields.total_quantity}
          />
          <Field
            name="student_quantity"
            label="For students"
            type="number"
            inputMode="numeric"
            min={0}
            max={total || undefined}
            value={students}
            onChange={(event) => setStudents(event.target.value)}
            error={fields.student_quantity ?? fields.ngo_quantity}
          />
        </div>
        <p aria-live="polite" className="rounded-lg bg-accent px-4 py-3 text-accent-foreground">
          {splitKnown
            ? `${ngoPortions} ${ngoPortions === 1 ? 'portion goes' : 'portions go'} to NGOs.`
            : 'The portions left over go to NGOs.'}
        </p>

        <Field
          name="prepared_at"
          label="Prepared at"
          type="datetime-local"
          defaultValue={openedAt}
          error={fields.prepared_at}
        />
        <Field
          name="pickup_deadline"
          label="Collect before"
          type="datetime-local"
          min={openedAt}
          hint="The latest time the food is still good to eat. India time."
          error={fields.pickup_deadline}
        />

        <LocationPicker
          label="Pickup location"
          value={location}
          onChange={setLocation}
          error={
            locationMissing && !location
              ? 'Use your current location or place a pin on the map.'
              : (fields.latitude ?? fields.longitude)
          }
        />
        <Field
          name="pickup_address"
          label="Address"
          maxLength={500}
          error={fields.pickup_address}
        />
        <TextAreaField
          name="pickup_instructions"
          label="Where exactly to collect"
          placeholder="Main Canteen, Ground Floor"
          required
          maxLength={1000}
          error={fields.pickup_instructions}
        />

        <p className="text-sm text-muted-foreground">
          An automated check reviews your donation before anyone sees it. The check does not certify
          that the food is safe. You are responsible for accurate details and safe handling.
        </p>
        {error && <FormError message={error.message} />}
        <div className="flex gap-3">
          <Link
            to="/donor"
            className="inline-flex h-11 items-center rounded-lg px-5 font-medium hover:bg-muted"
          >
            Back
          </Link>
          <Button type="submit" size="lg" className="flex-1" disabled={create.isPending}>
            {create.isPending ? 'Submitting…' : 'Submit donation'}
          </Button>
        </div>
      </form>
    </div>
  )
}
