import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from '@tanstack/react-router'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AppShell } from './app-shell'
import { AuthProvider } from '@/features/auth/auth-provider'
import { DiscoveryWorkspace } from '@/features/discovery/discovery-workspace'

vi.mock('@clerk/react', () => ({
  ClerkProvider: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="clerk-provider">{children}</div>
  ),
  UserButton: () => <button data-testid="clerk-user-button">Profile</button>,
  useAuth: () => ({
    isLoaded: true,
    isSignedIn: true,
    getToken: vi.fn(async () => 'mock-clerk-jwt'),
    signOut: vi.fn(async () => {}),
  }),
  useClerk: () => ({
    openSignIn: vi.fn(),
    openSignUp: vi.fn(),
    signOut: vi.fn(async () => {}),
  }),
}))

function renderClerkSignedInApp(meResponse: Response) {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input.toString()
    if (url === '/api/config') {
      return new Response(
        JSON.stringify({
          appEnv: 'local',
          clerkPublishableKey: 'pk_test_Y2xlcmsuZXhhbXBsZS5jb20k',
          features: {
            discovery: true,
            manualDirectory: true,
            devAllowDraft: false,
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      )
    }
    if (url === '/api/me') {
      return meResponse.clone()
    }
    if (
      url.startsWith('/api/discovery/threads') ||
      url.startsWith('/api/me/saved-doctors')
    ) {
      return new Response(JSON.stringify({ items: [] }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }
    throw new Error(`Unexpected fetch: ${url}`)
  })

  const rootRoute = createRootRoute({
    component: () => (
      <AuthProvider>
        <AppShell>
          <DiscoveryWorkspace />
        </AppShell>
      </AuthProvider>
    ),
  })
  const indexRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/',
    component: () => null,
  })
  const directoryRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/directory',
    component: () => null,
  })
  const historyRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/history',
    component: () => null,
  })
  const adminRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/admin/catalog',
    component: () => null,
  })
  const adminIngestionRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/admin/ingestion',
    component: () => null,
  })
  const clinicalRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/clinical/review',
    component: () => null,
  })

  const router = createRouter({
    routeTree: rootRoute.addChildren([
      indexRoute,
      directoryRoute,
      historyRoute,
      adminRoute,
      adminIngestionRoute,
      clinicalRoute,
    ]),
    history: createMemoryHistory({ initialEntries: ['/'] }),
  })

  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
}

describe('Clerk signed-in header and consent gate regression', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('shows Clerk UserButton, Sign Out, and a session error card instead of a ghost Confirmation needed above guard when /api/me fails', async () => {
    renderClerkSignedInApp(
      new Response(
        JSON.stringify({ detail: 'Clerk JWKS URL is not configured.' }),
        { status: 401, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    await screen.findByTestId('clerk-provider')
    expect(await screen.findByTestId('clerk-user-button')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Sign In$/i })).toBeNull()
    expect(screen.queryByRole('button', { name: /^Sign Up$/i })).toBeNull()

    await waitFor(
      () => {
        expect(screen.queryByText(/Checking your session/i)).toBeNull()
      },
      { timeout: 3000 },
    )

    expect(screen.queryByText(/Confirmation needed above/i)).toBeNull()
    expect(screen.getByText(/We couldn't verify your session/i)).toBeTruthy()
    expect(screen.getByRole('button', { name: /Try again/i })).toBeTruthy()
  })

  it('shows Patient badge, Clerk UserButton, and ConsentGate when /api/me succeeds for a newly signed-up user', async () => {
    renderClerkSignedInApp(
      new Response(
        JSON.stringify({
          kind: 'user',
          userId: '11111111-1111-1111-1111-111111111111',
          clerkUserId: 'user_clerk_new',
          role: 'patient',
          roles: ['patient'],
          isActive: true,
          guestSessionId: null,
          guestExpiresAt: null,
          hasTransferableGuestSession: false,
          consent: {
            activeVersion: '2026-12-01',
            acceptedVersion: null,
            isAccepted: false,
            acceptedAt: null,
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    const roleBadge = await screen.findByTestId('user-role-badge')
    expect(roleBadge.textContent).toBe('Patient')
    expect(screen.getByTestId('clerk-user-button')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Sign In$/i })).toBeNull()
    expect(
      await screen.findByRole('region', { name: /before you begin/i }),
    ).toBeTruthy()
    expect(screen.getByText(/Confirmation needed above/i)).toBeTruthy()
  })
})
