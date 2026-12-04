import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AuthProvider, useIdentity } from './auth-provider'

const clerkProviderSpy = vi.fn()
const mockGetToken = vi.fn(async () => 'mock-clerk-jwt')

vi.mock('@clerk/react', () => ({
  ClerkProvider: ({
    publishableKey,
    children,
  }: {
    publishableKey: string
    children: React.ReactNode
  }) => {
    clerkProviderSpy(publishableKey)
    return <div data-testid="clerk-provider">{children}</div>
  },
  useAuth: () => ({
    isLoaded: true,
    isSignedIn: true,
    getToken: mockGetToken,
    signOut: vi.fn(async () => {}),
  }),
  useClerk: () => ({
    openSignIn: vi.fn(),
    openSignUp: vi.fn(),
    signOut: vi.fn(async () => {}),
  }),
}))

function IdentityProbe() {
  const identity = useIdentity()
  if (identity.isLoading) {
    return <div>loading-identity</div>
  }
  return (
    <div>
      <span data-testid="auth-mode">{identity.authMode}</span>
      <span data-testid="kind">{identity.me?.kind ?? 'none'}</span>
      <span data-testid="guest-id">{identity.me?.guestSessionId ?? ''}</span>
      <span data-testid="role">{identity.me?.role ?? 'none'}</span>
      <span data-testid="is-catalog-admin">
        {String(identity.hasRole('catalog_administrator'))}
      </span>
      <span data-testid="can-access-history">
        {String(identity.canAccessSavedHistory)}
      </span>
    </div>
  )
}

function renderWithQuery(ui: React.ReactElement) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>,
  )
}

describe('AuthProvider', () => {
  afterEach(() => {
    cleanup()
    clerkProviderSpy.mockClear()
    mockGetToken.mockClear()
    vi.restoreAllMocks()
  })

  it('uses fallback mode in APP_ENV=test and automatically bootstraps a guest session when anonymous', async () => {
    let meCalls = 0
    let guestPostCalls = 0

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString()
      if (url === '/api/config') {
        return new Response(
          JSON.stringify({
            appEnv: 'test',
            clerkPublishableKey: 'pk_test_should_not_mount_in_test_env',
            features: {
              discovery: true,
              manualDirectory: true,
              devAllowDraft: false,
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url === '/api/guest-sessions' && init?.method === 'POST') {
        guestPostCalls += 1
        return new Response(
          JSON.stringify({
            guestSessionId: '11111111-1111-1111-1111-111111111111',
            expiresAt: '2026-12-05T10:00:00Z',
          }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url === '/api/me') {
        meCalls += 1
        if (meCalls === 1) {
          return new Response(
            JSON.stringify({
              kind: 'anonymous',
              roles: [],
              consent: {
                activeVersion: '2026-12-01',
                acceptedVersion: null,
                isAccepted: false,
                acceptedAt: null,
              },
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          )
        }
        return new Response(
          JSON.stringify({
            kind: 'guest',
            guestSessionId: '11111111-1111-1111-1111-111111111111',
            guestExpiresAt: '2026-12-05T10:00:00Z',
            roles: [],
            consent: {
              activeVersion: '2026-12-01',
              acceptedVersion: null,
              isAccepted: false,
              acceptedAt: null,
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      throw new Error(`Unexpected fetch: ${url}`)
    })

    renderWithQuery(
      <AuthProvider>
        <IdentityProbe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('kind').textContent).toBe('guest')
    })

    expect(clerkProviderSpy).not.toHaveBeenCalled()
    expect(guestPostCalls).toBe(1)
    expect(screen.getByTestId('auth-mode').textContent).toBe('fallback')
    expect(screen.getByTestId('guest-id').textContent).toBe(
      '11111111-1111-1111-1111-111111111111',
    )
    expect(screen.getByTestId('can-access-history').textContent).toBe('false')
  })

  it('mounts ClerkProvider from runtime config when appEnv is not test and clerkPublishableKey is configured', async () => {
    let sawBearerHeader = false
    let guestPostCalls = 0

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString()
      if (url === '/api/config') {
        return new Response(
          JSON.stringify({
            appEnv: 'dev',
            clerkPublishableKey: 'pk_test_runtime_key',
            features: {
              discovery: true,
              manualDirectory: true,
              devAllowDraft: false,
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url === '/api/guest-sessions') {
        guestPostCalls += 1
        return new Response('{}', { status: 201 })
      }
      if (url === '/api/me') {
        const headers = new Headers(init?.headers)
        if (headers.get('Authorization') === 'Bearer mock-clerk-jwt') {
          sawBearerHeader = true
        }
        return new Response(
          JSON.stringify({
            kind: 'user',
            userId: '22222222-2222-2222-2222-222222222222',
            clerkUserId: 'user_123',
            role: 'catalog_administrator',
            roles: ['catalog_administrator', 'patient'],
            isActive: true,
            consent: {
              activeVersion: '2026-12-01',
              acceptedVersion: '2026-12-01',
              isAccepted: true,
              acceptedAt: '2026-12-04T09:00:00Z',
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      throw new Error(`Unexpected fetch: ${url}`)
    })

    renderWithQuery(
      <AuthProvider>
        <IdentityProbe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('kind').textContent).toBe('user')
    })

    expect(clerkProviderSpy).toHaveBeenCalledWith('pk_test_runtime_key')
    expect(sawBearerHeader).toBe(true)
    expect(guestPostCalls).toBe(0)
    expect(screen.getByTestId('auth-mode').textContent).toBe('clerk')
    expect(screen.getByTestId('role').textContent).toBe('catalog_administrator')
    expect(screen.getByTestId('is-catalog-admin').textContent).toBe('true')
    expect(screen.getByTestId('can-access-history').textContent).toBe('true')
  })
})
