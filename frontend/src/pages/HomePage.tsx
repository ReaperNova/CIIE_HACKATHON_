import { useAuth } from '@/hooks/useAuth'

const VERIFICATION = {
  PENDING: 'Verification pending. An admin must approve your organisation before you can collect in bulk.',
  VERIFIED: 'Your organisation is verified for bulk collection.',
  REJECTED: 'Your organisation was not verified, so bulk collection is unavailable.',
}

/** Placeholder shown after login. Each role gets its own dashboard in Phases 3 and 4. */
export function HomePage() {
  const { user } = useAuth()
  if (!user) return null
  const place =
    user.donor_profile?.organisation_name ??
    user.ngo_profile?.organisation_name ??
    user.student_profile?.college_name

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-3xl font-semibold text-primary">Hello, {user.name}</h1>
        {place && <p className="mt-1 text-lg text-muted-foreground">{place}</p>}
      </div>
      {user.ngo_profile && (
        <p className="rounded-lg bg-accent p-4 text-accent-foreground">
          {VERIFICATION[user.ngo_profile.verification_status]}
        </p>
      )}
      <p className="rounded-2xl border bg-card p-6 text-muted-foreground">
        Your dashboard is not ready yet.
      </p>
    </div>
  )
}
