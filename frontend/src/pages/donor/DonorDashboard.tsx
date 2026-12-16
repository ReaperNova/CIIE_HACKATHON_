import { Plus } from 'lucide-react'
import { Link } from 'react-router'
import { QueryState } from '@/components/QueryState'
import { buttonVariants } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { useMyListings } from '@/hooks/useListings'
import { DonorListingCard } from '@/pages/donor/DonorListingCard'
import { IncomingClaims } from '@/pages/donor/IncomingClaims'
import type { DonorListing } from '@/services/listings'

function Section({ title, listings }: { title: string; listings: DonorListing[] }) {
  if (listings.length === 0) return null
  return (
    <section>
      <h2 className="mb-4 text-xl font-semibold">{title}</h2>
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {listings.map((listing) => (
          <DonorListingCard key={listing.id} listing={listing} />
        ))}
      </ul>
    </section>
  )
}

export function DonorDashboard() {
  const { user } = useAuth()
  const query = useMyListings()
  const { data } = query
  const isOpen = ({ status }: DonorListing) => status === 'ACTIVE' || status === 'PENDING_AI'

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold text-primary">Your donations</h1>
          <p className="mt-1 text-muted-foreground">{user?.donor_profile?.organisation_name}</p>
        </div>
        <Link to="/donor/new" className={buttonVariants({ size: 'lg' })}>
          <Plus aria-hidden />
          Donate food
        </Link>
      </div>

      <IncomingClaims />
      <QueryState query={query} loading="Loading your donations…" />
      {data?.length === 0 && (
        <p className="rounded-2xl border border-dashed p-10 text-center text-muted-foreground">
          You have not donated anything yet. Your donations appear here.
        </p>
      )}
      {data && (
        <>
          <Section title="Current" listings={data.filter(isOpen)} />
          <Section title="Past" listings={data.filter((listing) => !isOpen(listing))} />
        </>
      )}
    </div>
  )
}
