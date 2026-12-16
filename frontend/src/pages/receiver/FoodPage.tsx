import { lazy, Suspense } from 'react'
import { useParams } from 'react-router'
import { BackLink } from '@/components/BackLink'
import { QueryState } from '@/components/QueryState'
import { ReportForm } from '@/components/ReportForm'
import { useAuth } from '@/hooks/useAuth'
import { useNearbyListing } from '@/hooks/useListings'
import { ClaimForm } from '@/pages/receiver/ClaimForm'
import { formatPortions } from '@/utils/portions'
import { formatTime } from '@/utils/time'

const LocationMap = lazy(() => import('@/components/LocationMap'))

export function FoodPage({ home }: { home: string }) {
  const { id = '' } = useParams()
  const { user } = useAuth()
  const query = useNearbyListing(id)
  const food = query.data

  return (
    <div className="space-y-4">
      <BackLink to={home}>All nearby food</BackLink>
      <QueryState query={query} loading="Loading…" />
      {food && (
        <article className="grid gap-6 md:grid-cols-2">
          <img
            src={food.image_url}
            alt={food.food_name}
            className="aspect-4/3 w-full rounded-2xl bg-muted object-cover"
          />
          <div className="space-y-5">
            <div>
              <h1 className="text-3xl font-semibold text-primary wrap-anywhere">
                {food.food_name}
              </h1>
              <p className="mt-1 text-muted-foreground wrap-anywhere">{food.donor_name}</p>
            </div>
            <p className="inline-block rounded-full bg-accent px-4 py-1.5 font-medium text-accent-foreground">
              {food.available_quantity > 0
                ? `${formatPortions(food.available_quantity)} left`
                : 'All portions are taken'}
            </p>
            {food.description && (
              <p className="whitespace-pre-line wrap-anywhere">{food.description}</p>
            )}
            <dl className="grid grid-cols-2 gap-4">
              <div>
                <dt className="text-sm text-muted-foreground">Prepared</dt>
                <dd className="font-medium">{formatTime(food.prepared_at)}</dd>
              </div>
              <div>
                <dt className="text-sm text-muted-foreground">Collect before</dt>
                <dd className="font-medium">{formatTime(food.pickup_deadline)}</dd>
              </div>
            </dl>
            <p className="text-sm text-muted-foreground">
              The donor is responsible for this food. Our automated check does not certify that it
              is safe to eat.
            </p>
            <ClaimForm food={food} isNGO={user?.role === 'NGO'} claimsPath={`${home}/claims`} />
          </div>
          <section className="space-y-3 md:col-span-2">
            <h2 className="text-xl font-semibold">Where to collect</h2>
            <p className="wrap-anywhere">
              <span className="font-medium whitespace-pre-line">{food.pickup_instructions}</span>
              <br />
              <span className="text-muted-foreground">
                {food.pickup_address} · {food.distance_km} km away
              </span>
            </p>
            <div className="h-72 overflow-hidden rounded-2xl border">
              <Suspense fallback={<div className="size-full animate-pulse bg-muted" />}>
                <LocationMap value={food} />
              </Suspense>
            </div>
            <ReportForm path={`/listings/${food.id}`} label="Report this donation" />
          </section>
        </article>
      )}
    </div>
  )
}
