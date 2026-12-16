import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import * as listings from '@/services/listings'

const MY_LISTINGS = ['listings', 'mine']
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
export const useUpdatePickup = () =>
  useListingMutation(({ id, instructions }: { id: string; instructions: string }) =>
    listings.updatePickupInstructions(id, instructions),
  )
