import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { PENDING_NGOS } from '@/hooks/queryKeys'
import { decideNGO, getPendingNGOs, type NGODecision } from '@/services/admin'

export const usePendingNGOs = () =>
  useQuery({ queryKey: PENDING_NGOS, queryFn: getPendingNGOs })

export function useDecideNGO() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: NGODecision }) => decideNGO(id, status),
    onSettled: () => queryClient.invalidateQueries({ queryKey: PENDING_NGOS }),
  })
}
