import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ME, NEARBY } from '@/hooks/queryKeys'
import { updateLocation } from '@/services/auth'

export function useUpdateLocation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: updateLocation,
    onSuccess: (user) => {
      queryClient.setQueryData(ME, user)
      // Distances from the old place are wrong now, so do not show them while reloading.
      queryClient.removeQueries({ queryKey: NEARBY })
    },
  })
}
