import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { SavedHistoryPage } from './history'
import type { IdentityContextValue } from '@/features/auth/auth-provider'

const mockUseIdentity = vi.fn<() => IdentityContextValue>()

vi.mock('@/features/auth/auth-provider', () => ({
  useIdentity: () => mockUseIdentity(),
}))

vi.mock('@tanstack/react-router', () => ({
  createFileRoute: () => () => ({}),
  Link: ({
    children,
    to,
    search,
    ...rest
  }: {
    children: React.ReactNode
    to: string
    search?: Record<string, string | undefined>
    className?: string
  }) => {
    const qs = search?.threadId ? `?threadId=${search.threadId}` : ''
    return (
      <a href={`${to}${qs}`} {...rest}>
        {children}
      </a>
    )
  },
}))

describe('SavedHistoryPage', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('lists saved threads and saved doctors for signed-in Patients and supports deletion', async () => {
    mockUseIdentity.mockReturnValue({
      me: {
        kind: 'user',
        userId: 'user-1',
        clerkUserId: 'clerk-1',
        role: 'patient',
        roles: ['patient'],
        isActive: true,
        hasTransferableGuestSession: false,
        consent: {
          activeVersion: '1.0',
          acceptedVersion: '1.0',
          isAccepted: true,
          acceptedAt: '2026-12-06T10:00:00Z',
        },
      },
      isLoading: false,
      isError: false,
      isBootstrappingGuest: false,
      isAuthenticated: true,
      isGuest: false,
      authMode: 'fallback',
      hasRole: (role) => role === 'patient',
      canAccessPatientContent: true,
      canAccessSavedHistory: true,
      refreshIdentity: vi.fn().mockResolvedValue(undefined),
      openSignIn: vi.fn(),
      openSignUp: vi.fn(),
      signOut: vi.fn().mockResolvedValue(undefined),
    })

    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockImplementation((input, init) => {
        const url = String(input)
        const method = init?.method ?? 'GET'
        if (url.endsWith('/api/discovery/threads') && method === 'GET') {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                items: [
                  {
                    id: 'thread-abc',
                    title: 'Skin rash in Colombo',
                    createdAt: '2026-12-06T09:00:00Z',
                    updatedAt: '2026-12-06T09:05:00Z',
                    turnCount: 2,
                    lastSafetyOutcome: 'routine',
                  },
                ],
              }),
              { status: 200, headers: { 'Content-Type': 'application/json' } },
            ),
          )
        }
        if (url.endsWith('/api/discovery/saved-doctors') && method === 'GET') {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                items: [
                  {
                    id: 'save-1',
                    doctorId: 'doc-1',
                    note: null,
                    createdAt: '2026-12-06T09:05:00Z',
                    doctor: {
                      doctorId: 'doc-1',
                      canonicalName: 'Dr. Nimali Perera',
                      title: 'Consultant Dermatologist',
                      qualificationsText: 'MBBS, MD',
                      verificationStatus: 'specialist_verified',
                      verificationBadgeLabel: 'Verified Specialist (SLMC)',
                      specialtyCodes: ['dermatology'],
                    },
                  },
                ],
              }),
              { status: 200, headers: { 'Content-Type': 'application/json' } },
            ),
          )
        }
        if (method === 'DELETE') {
          return Promise.resolve(new Response(null, { status: 204 }))
        }
        return Promise.resolve(new Response('{}', { status: 200 }))
      })

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })

    render(
      <QueryClientProvider client={queryClient}>
        <SavedHistoryPage />
      </QueryClientProvider>,
    )

    const threadLink = await screen.findByRole('link', {
      name: /skin rash in colombo/i,
    })
    expect(threadLink.getAttribute('href')).toBe('/discover?threadId=thread-abc')
    expect(await screen.findByText('Dr. Nimali Perera')).toBeTruthy()

    fireEvent.click(
      screen.getByRole('button', { name: /delete conversation/i }),
    )
    await waitFor(() => {
      expect(
        fetchSpy.mock.calls.some(
          ([url, init]) =>
            String(url).includes('/api/discovery/threads/thread-abc') &&
            init?.method === 'DELETE',
        ),
      ).toBe(true)
    })
  })
})
