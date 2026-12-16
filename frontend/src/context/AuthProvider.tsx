import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { AuthContext, type Auth } from '@/context/auth-context'
import { ME } from '@/hooks/queryKeys'
import { setSessionExpiredHandler } from '@/services/api'
import * as authService from '@/services/auth'
import { clearTokens, loadTokens, saveTokens } from '@/services/tokens'

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [signedIn, setSignedIn] = useState(() => loadTokens() !== null)
  const me = useQuery({
    queryKey: ME,
    queryFn: authService.getMe,
    enabled: signedIn,
    retry: false,
  })

  const logout = useCallback(() => {
    clearTokens()
    setSignedIn(false)
    // Nothing from this account may be visible to the next one.
    queryClient.clear()
  }, [queryClient])

  useEffect(() => setSessionExpiredHandler(logout), [logout])

  const value = useMemo<Auth>(() => {
    const start = async (request: ReturnType<typeof authService.login>) => {
      const response = await request
      saveTokens(response)
      queryClient.setQueryData(ME, response.user)
      setSignedIn(true)
      return response.user
    }
    return {
      user: signedIn ? (me.data ?? null) : null,
      loading: signedIn && me.isPending,
      error: signedIn && !me.data ? me.error : null,
      retry: () => void me.refetch(),
      login: (data) => start(authService.login(data)),
      register: (data) => start(authService.register(data)),
      logout,
    }
  }, [signedIn, me, queryClient, logout])

  return <AuthContext value={value}>{children}</AuthContext>
}
