import { useState, type FormEvent } from 'react'
import { Link, Navigate, useParams } from 'react-router'
import { Field } from '@/components/Field'
import { FormError } from '@/components/FormError'
import type { Coordinates } from '@/components/LocationMap'
import { LocationPicker } from '@/components/LocationPicker'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { toApiError, type ApiError } from '@/services/api'
import type { Registration } from '@/services/auth'
import { homePath, roleOptions, type RoleOption } from '@/utils/roles'

export function RegisterPage() {
  const { role: slug } = useParams()
  const { user } = useAuth()
  const option = roleOptions.find((candidate) => candidate.slug === slug)

  if (user) return <Navigate to={homePath[user.role]} replace />
  if (!option) return <Navigate to="/" replace />
  // The key resets the form when the role in the address changes.
  return <RegisterForm key={option.role} option={option} />
}

function RegisterForm({ option }: { option: RoleOption }) {
  const { role } = option
  const { register } = useAuth()
  const [location, setLocation] = useState<Coordinates | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)
  const fields = error?.fields ?? {}
  const needsLocation = role !== 'DONOR'

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = Object.fromEntries(new FormData(event.currentTarget))
    if (needsLocation && !location) {
      setError({
        code: 'location_missing',
        message: 'Set your location to continue.',
        fields: { latitude: 'Use your current location or place a pin on the map.' },
      })
      return
    }
    setBusy(true)
    setError(null)
    try {
      await register({
        ...values,
        ...(needsLocation && location),
        ...(role === 'STUDENT' && { accepts_no_reselling: values.accepts_no_reselling === 'on' }),
        role,
      } as Registration)
    } catch (caught) {
      setError(toApiError(caught))
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-lg rounded-2xl border bg-card p-6 sm:p-8">
      <h1 className="text-2xl font-semibold">Join as {role === 'NGO' ? 'an NGO' : `a ${option.slug}`}</h1>
      <p className="mt-1 text-muted-foreground">{option.description}</p>
      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <Field name="name" label="Your name" autoComplete="name" maxLength={120} error={fields.name} />
        <Field name="email" label="Email" type="email" autoComplete="email" error={fields.email} />
        <Field
          name="password"
          label="Password"
          type="password"
          autoComplete="new-password"
          minLength={8}
          maxLength={128}
          hint="At least 8 characters."
          error={fields.password}
        />

        {role !== 'STUDENT' && (
          <Field
            name="organisation_name"
            label="Organisation name"
            autoComplete="organization"
            maxLength={200}
            error={fields.organisation_name}
          />
        )}
        {role === 'DONOR' && (
          <Field
            name="contact_information"
            label="Contact phone or email"
            maxLength={200}
            error={fields.contact_information}
          />
        )}
        {role === 'STUDENT' && (
          <Field
            name="college_name"
            label="College name"
            maxLength={200}
            error={fields.college_name}
          />
        )}
        {role === 'NGO' && (
          <>
            <Field
              name="registration_number"
              label="NGO registration number"
              maxLength={100}
              hint="An admin checks this before you can collect in bulk."
              error={fields.registration_number}
            />
            <Field
              name="authorised_representative"
              label="Authorised representative"
              maxLength={120}
              hint="The person responsible for collections."
              error={fields.authorised_representative}
            />
          </>
        )}

        {needsLocation && (
          <>
            <LocationPicker
              label={role === 'NGO' ? 'Organisation location' : 'Your location or college'}
              value={location}
              onChange={setLocation}
              error={location ? undefined : (fields.latitude ?? fields.longitude)}
            />
            <Field
              name="address"
              label="Address"
              autoComplete="street-address"
              maxLength={500}
              error={fields.address}
            />
          </>
        )}

        {role === 'STUDENT' && (
          <label className="flex items-start gap-3 rounded-lg bg-muted p-4 text-sm">
            <input
              type="checkbox"
              name="accepts_no_reselling"
              required
              className="mt-0.5 size-5 shrink-0 accent-primary"
            />
            I will collect food for myself only, and I will not resell it.
          </label>
        )}

        {error && <FormError message={error.message} />}
        <Button type="submit" size="lg" className="w-full" disabled={busy}>
          {busy ? 'Creating your account…' : 'Create account'}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted-foreground">
        Already have an account?{' '}
        <Link to="/login" className="font-medium text-primary underline underline-offset-4">
          Log in
        </Link>
      </p>
    </div>
  )
}
