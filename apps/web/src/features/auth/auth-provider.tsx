import { ClerkProvider, useAuth as useClerkAuth, useClerk } from '@clerk/react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react'

import {
  IDENTITY_ME_QUERY_KEY,
  guestSessionResponseSchema,
  meResponseSchema,
} from './types'
import type { MeResponse, Role } from './types'
import { apiJson, setAuthTokenProvider } from '@/lib/api-client'
import { useRuntimeConfig } from '@/lib/runtime-config'

export type AuthMode = 'clerk' | 'fallback'

interface AuthBridgeState {
  authMode: AuthMode
  isAuthReady: boolean
  isClerkSignedIn: boolean
  openSignIn: () => void
  openSignUp: () => void
  signOut: () => Promise<void>
}

export interface IdentityContextValue {
  me: MeResponse | undefined
  isLoading: boolean
  isError: boolean
  isBootstrappingGuest: boolean
  isAuthenticated: boolean
  isClerkSignedIn?: boolean
  isGuest: boolean
  authMode: AuthMode
  hasRole: (role: Role) => boolean
  canAccessPatientContent: boolean
  canAccessSavedHistory: boolean
  refreshIdentity: () => Promise<void>
  openSignIn: () => void
  openSignUp: () => void
  signOut: () => Promise<void>
}

const IdentityContext = createContext<IdentityContextValue | null>(null)

async function fetchMe(): Promise<MeResponse> {
  const data = await apiJson<unknown>('/api/me')
  return meResponseSchema.parse(data)
}

async function createGuestSession() {
  const data = await apiJson<unknown>('/api/guest-sessions', {
    method: 'POST',
  })
  return guestSessionResponseSchema.parse(data)
}

function IdentitySessionProvider({
  bridge,
  children,
}: {
  bridge: AuthBridgeState
  children: React.ReactNode
}) {
  const queryClient = useQueryClient()
  const bootstrapAttemptedRef = useRef(false)

  const meQuery = useQuery({
    queryKey: IDENTITY_ME_QUERY_KEY,
    queryFn: fetchMe,
    enabled: bridge.isAuthReady,
    staleTime: 30 * 1000,
    retry: 1,
  })

  const guestBootstrapMutation = useMutation({
    mutationFn: createGuestSession,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: IDENTITY_ME_QUERY_KEY })
    },
  })

  const needsGuestBootstrap =
    bridge.isAuthReady &&
    meQuery.isSuccess &&
    meQuery.data.kind === 'anonymous' &&
    !guestBootstrapMutation.isPending

  useEffect(() => {
    if (needsGuestBootstrap && !bootstrapAttemptedRef.current) {
      bootstrapAttemptedRef.current = true
      guestBootstrapMutation.mutate()
    }
  }, [needsGuestBootstrap, guestBootstrapMutation])

  useEffect(() => {
    if (meQuery.data && meQuery.data.kind !== 'anonymous') {
      bootstrapAttemptedRef.current = false
    }
  }, [meQuery.data])

  const refreshIdentity = useCallback(async () => {
    await queryClient.invalidateQueries({ queryKey: IDENTITY_ME_QUERY_KEY })
  }, [queryClient])

  const handleSignOut = useCallback(async () => {
    bootstrapAttemptedRef.current = false
    await bridge.signOut()
    await queryClient.invalidateQueries({ queryKey: IDENTITY_ME_QUERY_KEY })
  }, [bridge, queryClient])

  const value = useMemo<IdentityContextValue>(() => {
    const me = meQuery.data
    const isAuthenticated = me?.kind === 'user'
    const isGuest = me?.kind === 'guest'
    const isBootstrappingGuest =
      guestBootstrapMutation.isPending ||
      (me?.kind === 'anonymous' && !guestBootstrapMutation.isError)
    const isLoading =
      !bridge.isAuthReady || meQuery.isLoading || isBootstrappingGuest

    const hasRole = (role: Role): boolean => {
      if (!me || me.kind !== 'user') {
        return false
      }
      return me.roles.includes(role) || me.role === role
    }

    const isPlatformOperator = hasRole('platform_operator')
    const canAccessPatientContent =
      isGuest || (isAuthenticated && !isPlatformOperator)
    const canAccessSavedHistory = isAuthenticated && !isPlatformOperator

    return {
      me,
      isLoading,
      isError: meQuery.isError,
      isBootstrappingGuest,
      isAuthenticated,
      isClerkSignedIn: bridge.isClerkSignedIn,
      isGuest,
      authMode: bridge.authMode,
      hasRole,
      canAccessPatientContent,
      canAccessSavedHistory,
      refreshIdentity,
      openSignIn: bridge.openSignIn,
      openSignUp: bridge.openSignUp,
      signOut: handleSignOut,
    }
  }, [
    bridge,
    guestBootstrapMutation.isError,
    guestBootstrapMutation.isPending,
    handleSignOut,
    meQuery.data,
    meQuery.isError,
    meQuery.isLoading,
    refreshIdentity,
  ])

  return (
    <IdentityContext.Provider value={value}>
      {children}
    </IdentityContext.Provider>
  )
}

function ClerkAuthBridge({ children }: { children: React.ReactNode }) {
  const { isLoaded, isSignedIn, getToken, signOut } = useClerkAuth()
  const clerk = useClerk()
  const queryClient = useQueryClient()
  const [tokenReady, setTokenReady] = useState(false)

  useEffect(() => {
    if (!isLoaded) {
      return
    }
    setAuthTokenProvider(() => getToken())
    setTokenReady(true)
    return () => {
      setAuthTokenProvider(null)
    }
  }, [getToken, isLoaded])

  useEffect(() => {
    if (tokenReady) {
      void queryClient.invalidateQueries({ queryKey: IDENTITY_ME_QUERY_KEY })
    }
  }, [isSignedIn, queryClient, tokenReady])

  const bridge = useMemo<AuthBridgeState>(
    () => ({
      authMode: 'clerk',
      isAuthReady: isLoaded && tokenReady,
      isClerkSignedIn: Boolean(isSignedIn),
      openSignIn: () => clerk.openSignIn(),
      openSignUp: () => clerk.openSignUp(),
      signOut: async () => {
        await signOut()
      },
    }),
    [clerk, isLoaded, isSignedIn, signOut, tokenReady],
  )

  return (
    <IdentitySessionProvider bridge={bridge}>
      {children}
    </IdentitySessionProvider>
  )
}

function FallbackAuthBridge({
  isConfigReady,
  children,
}: {
  isConfigReady: boolean
  children: React.ReactNode
}) {
  useEffect(() => {
    setAuthTokenProvider(null)
  }, [])

  const bridge = useMemo<AuthBridgeState>(
    () => ({
      authMode: 'fallback',
      isAuthReady: isConfigReady,
      isClerkSignedIn: false,
      openSignIn: () => {},
      openSignUp: () => {},
      signOut: async () => {},
    }),
    [isConfigReady],
  )

  return (
    <IdentitySessionProvider bridge={bridge}>
      {children}
    </IdentitySessionProvider>
  )
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const { data: config, isLoading, isError } = useRuntimeConfig()

  const clerkPublishableKey = config?.clerkPublishableKey.trim() ?? ''
  const useClerkProvider =
    Boolean(config) &&
    config?.appEnv !== 'test' &&
    clerkPublishableKey.length > 0

  if (useClerkProvider) {
    return (
      <ClerkProvider publishableKey={clerkPublishableKey}>
        <ClerkAuthBridge>{children}</ClerkAuthBridge>
      </ClerkProvider>
    )
  }

  return (
    <FallbackAuthBridge isConfigReady={!isLoading || isError}>
      {children}
    </FallbackAuthBridge>
  )
}

export function useIdentity(): IdentityContextValue {
  const context = useContext(IdentityContext)
  if (!context) {
    throw new Error('useIdentity must be used within an AuthProvider')
  }
  return context
}
