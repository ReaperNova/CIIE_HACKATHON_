import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { CLAIMS, LISTINGS, NOTIFICATIONS } from '@/hooks/queryKeys'
import * as notifications from '@/services/notifications'

const DEFAULT_POLL_SECONDS = 30

export function useNotifications() {
  const queryClient = useQueryClient()
  const query = useQuery({
    queryKey: NOTIFICATIONS,
    queryFn: notifications.getNotifications,
    // The server decides how often, with NOTIFICATION_POLL_SECONDS.
    refetchInterval: ({ state }) => (state.data?.poll_seconds ?? DEFAULT_POLL_SECONDS) * 1000,
  })

  // A new notification means that the food on screen may be out of date.
  const newest = query.data?.notifications[0]?.id
  const previous = useRef(newest)
  useEffect(() => {
    if (previous.current && newest !== previous.current) {
      void queryClient.invalidateQueries({ queryKey: LISTINGS })
      void queryClient.invalidateQueries({ queryKey: CLAIMS })
    }
    previous.current = newest
  }, [newest, queryClient])

  return query
}

function useReadMutation<Input>(mutationFn: (input: Input) => Promise<unknown>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: NOTIFICATIONS }),
  })
}

export const useMarkRead = () => useReadMutation(notifications.markRead)
export const useMarkAllRead = () => useReadMutation<void>(notifications.markAllRead)
