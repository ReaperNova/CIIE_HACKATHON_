import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { Field } from '@/components/Field'
import { FormError } from '@/components/FormError'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { toApiError, type ApiError } from '@/services/api'
import { homePath } from '@/utils/roles'

export function LoginPage() {
  const { user, login } = useAuth()
  const location = useLocation()
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)

  if (user) {
    // RequireRole sends the user to their own home if this page belongs to another role.
    const from = (location.state as { from?: string } | null)?.from
    return <Navigate to={from ?? homePath[user.role]} replace />
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError(null)
    try {
      await login({ email: String(form.get('email')), password: String(form.get('password')) })
    } catch (caught) {
      setError(toApiError(caught))
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-md rounded-2xl border bg-card p-6 sm:p-8">
      <h1 className="text-2xl font-semibold">Log in</h1>
      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        {error && <FormError message={error.message} />}
        <Field
          name="email"
          label="Email"
          type="email"
          autoComplete="email"
          error={error?.fields.email}
        />
        <Field name="password" label="Password" type="password" autoComplete="current-password" />
        <Button type="submit" size="lg" className="w-full" disabled={busy}>
          {busy ? 'Logging in…' : 'Log in'}
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted-foreground">
        New here?{' '}
        <Link to="/" className="font-medium text-primary underline underline-offset-4">
          Choose how to join
        </Link>
      </p>
    </div>
  )
}
