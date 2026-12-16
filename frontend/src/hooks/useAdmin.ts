import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ADMIN } from '@/hooks/queryKeys'
import * as admin from '@/services/admin'

const QUEUE_REFRESH_MS = 30_000

export const usePendingNGOs = () =>
  useQuery({
    queryKey: [...ADMIN, 'ngos'],
    queryFn: admin.getPendingNGOs,
    refetchInterval: QUEUE_REFRESH_MS,
  })

export const useReviewQueue = () =>
  useQuery({
    queryKey: [...ADMIN, 'review'],
    queryFn: admin.getReviewQueue,
    refetchInterval: QUEUE_REFRESH_MS,
  })

export const useAllDonations = () =>
  useQuery({ queryKey: [...ADMIN, 'donations'], queryFn: admin.getAllDonations })

export const useReports = () =>
  useQuery({
    queryKey: [...ADMIN, 'reports'],
    queryFn: admin.getReports,
    refetchInterval: QUEUE_REFRESH_MS,
  })

export const useUsers = (search: string) =>
  useQuery({
    queryKey: [...ADMIN, 'users', search],
    queryFn: () => admin.getUsers(search),
    placeholderData: keepPreviousData,
  })

function useAdminMutation<Input>(mutationFn: (input: Input) => Promise<unknown>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: ADMIN }),
  })
}

export const useDecideNGO = () => useAdminMutation(admin.decideNGO)
export const useReviewDonation = () => useAdminMutation(admin.reviewDonation)
export const useDecideReport = () => useAdminMutation(admin.decideReport)
export const useSetUserStatus = () => useAdminMutation(admin.setUserStatus)
