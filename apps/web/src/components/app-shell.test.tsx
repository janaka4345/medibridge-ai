import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from '@tanstack/react-router'
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AppShell } from './app-shell'
import { AuthProvider } from '@/features/auth/auth-provider'
import { RoleGuard } from '@/features/auth/role-guard'
import type { MeResponse } from '@/features/auth/types'

function mockApiForMe(me: MeResponse) {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input.toString()
    if (url === '/api/config') {
      return new Response(
        JSON.stringify({
          appEnv: 'test',
          clerkPublishableKey: '',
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
      return new Response(JSON.stringify(me), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }
    throw new Error(`Unexpected fetch: ${url}`)
  })
}

function renderShellAt(initialPath: string, me: MeResponse) {
  mockApiForMe(me)

  const rootRoute = createRootRoute({
    component: () => (
      <AuthProvider>
        <AppShell>
          <div data-testid="route-outlet">
            {initialPath === '/admin/catalog' ? (
              <RoleGuard
                allowedRoles={['catalog_administrator']}
                sectionTitle="Catalog Administration"
              >
                <div>Catalog Admin Workbench</div>
              </RoleGuard>
            ) : initialPath === '/clinical/review' ? (
              <RoleGuard
                allowedRoles={['clinical_reviewer']}
                sectionTitle="Clinical Review"
              >
                <div>Clinical Review Workbench</div>
              </RoleGuard>
            ) : initialPath === '/history' ? (
              <RoleGuard
                requireSignedIn
                requirePatientContent
                sectionTitle="Saved History"
              >
                <div>Saved History View</div>
              </RoleGuard>
            ) : (
              <div>Discovery Home</div>
            )}
          </div>
        </AppShell>
      </AuthProvider>
    ),
  })

  const indexRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/',
    component: () => null,
  })
  const discoverRoute = createRoute({
    getParentRoute: () => rootRoute,
    path: '/discover',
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
      discoverRoute,
      directoryRoute,
      historyRoute,
      adminRoute,
      adminIngestionRoute,
      clinicalRoute,
    ]),
    history: createMemoryHistory({ initialEntries: [initialPath] }),
  })

  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
}

const ACCEPTED_CONSENT = {
  activeVersion: '2026-12-01',
  acceptedVersion: '2026-12-01',
  isAccepted: true,
  acceptedAt: '2026-12-04T10:00:00Z',
}

describe('AppShell and RoleGuard', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('shows Discovery, Directory, Sign In, and Sign Up for guests while hiding Saved History and staff links', async () => {
    renderShellAt('/', {
      kind: 'guest',
      guestSessionId: '11111111-1111-1111-1111-111111111111',
      guestExpiresAt: '2026-12-05T10:00:00Z',
      roles: [],
      consent: ACCEPTED_CONSENT,
    })

    const discoveryLink = await screen.findByRole('link', {
      name: /doctor discovery/i,
    })
    expect(discoveryLink.getAttribute('href')).toBe('/discover')
    expect(
      screen.getByRole('link', { name: /medibridge ai/i }).getAttribute('href'),
    ).toBe('/')
    expect(screen.getByRole('link', { name: /directory/i })).toBeTruthy()
    expect(screen.getByRole('button', { name: /sign in/i })).toBeTruthy()
    expect(screen.getByRole('button', { name: /sign up/i })).toBeTruthy()

    expect(screen.queryByRole('link', { name: /saved history/i })).toBeNull()
    expect(screen.queryByRole('link', { name: /catalog admin/i })).toBeNull()
    expect(screen.queryByRole('link', { name: /review queue/i })).toBeNull()
    expect(screen.queryByRole('link', { name: /clinical review/i })).toBeNull()
  })

  it('shows Saved History for signed-in Patients and blocks /admin/catalog', async () => {
    renderShellAt('/admin/catalog', {
      kind: 'user',
      userId: '22222222-2222-2222-2222-222222222222',
      clerkUserId: 'user_patient_1',
      role: 'patient',
      roles: ['patient'],
      isActive: true,
      consent: ACCEPTED_CONSENT,
    })

    expect(
      await screen.findByRole('link', { name: /saved history/i }),
    ).toBeTruthy()
    expect(screen.queryByRole('link', { name: /catalog admin/i })).toBeNull()
    expect(screen.queryByText('Catalog Admin Workbench')).toBeNull()
    expect(await screen.findByText(/access restricted/i)).toBeTruthy()
  })

  it('shows Catalog Admin link and allows /admin/catalog for Catalog Administrator while blocking /clinical/review', async () => {
    const adminMe: MeResponse = {
      kind: 'user',
      userId: '33333333-3333-3333-3333-333333333333',
      clerkUserId: 'user_catalog_1',
      role: 'catalog_administrator',
      roles: ['catalog_administrator', 'patient'],
      isActive: true,
      consent: ACCEPTED_CONSENT,
    }

    renderShellAt('/admin/catalog', adminMe)

    expect(
      await screen.findByRole('link', { name: /catalog admin/i }),
    ).toBeTruthy()
    expect(screen.getByRole('link', { name: /review queue/i })).toBeTruthy()
    expect(screen.queryByRole('link', { name: /clinical review/i })).toBeNull()
    expect(await screen.findByText('Catalog Admin Workbench')).toBeTruthy()

    cleanup()
    vi.restoreAllMocks()

    renderShellAt('/clinical/review', adminMe)
    expect(await screen.findByText(/access restricted/i)).toBeTruthy()
    expect(screen.queryByText('Clinical Review Workbench')).toBeNull()
  })

  it('hides Saved History and blocks /history for Platform Operator', async () => {
    renderShellAt('/history', {
      kind: 'user',
      userId: '44444444-4444-4444-4444-444444444444',
      clerkUserId: 'user_operator_1',
      role: 'platform_operator',
      roles: ['patient', 'platform_operator'],
      isActive: true,
      consent: ACCEPTED_CONSENT,
    })

    expect(await screen.findByText(/access restricted/i)).toBeTruthy()
    expect(screen.queryByRole('link', { name: /saved history/i })).toBeNull()
    expect(screen.queryByText('Saved History View')).toBeNull()
  })
})
