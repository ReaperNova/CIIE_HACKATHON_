import { Clock, MapPin, Navigation } from 'lucide-react'
import { Link } from 'react-router'
import { QueryState } from '@/components/QueryState'
import { buttonVariants } from '@/components/ui/button'
import { useAuth } from '@/hooks/useAuth'
import { useNearby } from '@/hooks/useListings'
import type { NearbyListing } from '@/services/listings'
import { formatPortions } from '@/utils/portions'
import { formatTime } from '@/utils/time'

const UNVERIFIED = {
  PENDING:
    'An admin is checking your organisation. Bulk donations near you appear here once it is approved.',
  REJECTED: 'Your organisation was not verified, so bulk collection is unavailable.',
}

function FoodCard({ listing }: { listing: NearbyListing }) {
  return (
    <li>
      <Link
        to={`food/${listing.id}`}
        className="flex h-full flex-col overflow-hidden rounded-2xl border bg-card outline-none hover:border-primary focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <img src={listing.image_url} alt="" className="h-44 w-full bg-muted object-cover" />
        <div className="flex flex-1 flex-col gap-2 p-5">
          <h2 className="text-lg leading-snug font-semibold wrap-anywhere">{listing.food_name}</h2>
          <p className="text-sm text-muted-foreground wrap-anywhere">{listing.donor_name}</p>
          <p className="mt-1 self-start rounded-full bg-accent px-3 py-1 text-sm font-medium text-accent-foreground">
            {formatPortions(listing.available_quantity)} left
          </p>
          <div className="mt-auto flex flex-wrap gap-x-4 gap-y-1 pt-2 text-sm text-muted-foreground">
            <span className="flex items-center gap-1.5">
              <Navigation aria-hidden className="size-4" />
              {listing.distance_km} km away
            </span>
            <span className="flex items-center gap-1.5">
              <Clock aria-hidden className="size-4" />
              Before {formatTime(listing.pickup_deadline)}
            </span>
          </div>
        </div>
      </Link>
    </li>
  )
}

/** Home page for students and NGOs. */
export function NearbyPage() {
  const { user } = useAuth()
  const ngo = user?.ngo_profile
  const unverified = ngo && ngo.verification_status !== 'VERIFIED' ? ngo.verification_status : null
  const query = useNearby(!unverified)
  const { data } = query
  const address = (ngo ?? user?.student_profile)?.address

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold text-primary">
            {ngo ? 'Bulk donations near you' : 'Free food near you'}
          </h1>
          <p className="mt-2 flex flex-wrap items-center gap-x-2 text-muted-foreground">
            <MapPin aria-hidden className="size-4" />
            <span className="wrap-anywhere">{address}</span>
            <Link
              to="location"
              className="py-2 font-medium text-primary underline underline-offset-4"
            >
              Change
            </Link>
          </p>
        </div>
        <Link to="claims" className={buttonVariants({ size: 'lg', variant: 'secondary' })}>
          Your reservations
        </Link>
      </div>

      {unverified && (
        <p className="rounded-2xl bg-accent p-5 text-accent-foreground">{UNVERIFIED[unverified]}</p>
      )}
      <QueryState query={query} loading="Looking for food near you…" />
      {data?.listings.length === 0 && (
        <p className="rounded-2xl border border-dashed p-10 text-center text-muted-foreground">
          There is no food within {data.radius_km} km right now. Check again later.
        </p>
      )}
      {data && data.listings.length > 0 && (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data.listings.map((listing) => (
            <FoodCard key={listing.id} listing={listing} />
          ))}
        </ul>
      )}
    </div>
  )
}
