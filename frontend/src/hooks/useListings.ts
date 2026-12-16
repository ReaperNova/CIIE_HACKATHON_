import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { MY_LISTINGS, NEARBY } from '@/hooks/queryKeys'
import * as listings from '@/services/listings'

const PENDING_REFRESH_MS = 10_000

export function useMyListings() {
  return useQuery({
    queryKey: MY_LISTINGS,
    queryFn: listings.getMyListings,
    // Check again only while an AI result is outstanding.
    refetchInterval: ({ state }) =>
      state.data?.some((listing) => listing.status === 'PENDING_AI') ? PENDING_REFRESH_MS : false,
  })
}

export function useNearby(enabled: boolean) {
  return useQuery({ queryKey: NEARBY, queryFn: listings.getNearby, enabled, retry: 1 })
}

export function useNearbyListing(id: string) {
  return useQuery({
    queryKey: [...NEARBY, id],
    queryFn: () => listings.getNearbyListing(id),
    retry: false,
  })
}

function useListingMutation<Input>(mutationFn: (input: Input) => Promise<unknown>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    // Runs after failures too, because they often mean that the list is out of date.
    onSettled: () => queryClient.invalidateQueries({ queryKey: MY_LISTINGS }),
  })
}

export const useCreateListing = () => useListingMutation(listings.createListing)
export const useCancelListing = () => useListingMutation(listings.cancelListing)
export const useReleasePortions = () => useListingMutation(listings.releaseStudentPortions)
export const useUpdatePickup = () =>
  useListingMutation(({ id, instructions }: { id: string; instructions: string }) =>
    listings.updatePickupInstructions(id, instructions),
  )
