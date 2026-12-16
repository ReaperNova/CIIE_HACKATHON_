import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { INCOMING_CLAIMS, CLAIMS, LISTINGS, MY_CLAIMS } from '@/hooks/queryKeys'
import * as claims from '@/services/claims'

export const useMyClaims = () => useQuery({ queryKey: MY_CLAIMS, queryFn: claims.getMyClaims })

export const useIncomingClaims = () =>
  useQuery({ queryKey: INCOMING_CLAIMS, queryFn: claims.getIncomingClaims })

function useClaimMutation<Input>(mutationFn: (input: Input) => Promise<unknown>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    // Runs after failures too, because they often mean that someone else was faster.
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: CLAIMS }),
        queryClient.invalidateQueries({ queryKey: LISTINGS }),
      ]),
  })
}

export const useCreateClaim = () => useClaimMutation(claims.createClaim)
export const useAcceptRequest = () => useClaimMutation(claims.acceptRequest)
export const useRejectRequest = () => useClaimMutation(claims.rejectRequest)
export const useCancelClaim = () => useClaimMutation(claims.cancelClaim)
export const useCollectClaim = () => useClaimMutation(claims.collectClaim)

export const useSendReport = () => useMutation({ mutationFn: claims.sendReport })
