import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { DiscoverPage } from './discover'
import type { IdentityContextValue } from '@/features/auth/auth-provider'

const mockUseIdentity = vi.fn<() => IdentityContextValue>()
const mockUseSearch = vi.fn<() => { threadId?: string }>(() => ({}))

vi.mock('@/features/auth/auth-provider', () => ({
  useIdentity: () => mockUseIdentity(),
}))

vi.mock('@tanstack/react-router', () => ({
  createFileRoute: () => (options: Record<string, unknown>) => ({
    ...options,
    useSearch: () => mockUseSearch(),
  }),
  Link: ({
    children,
    to,
    ...rest
  }: {
    children: React.ReactNode
    to: string
    className?: string
  }) => (
    <a href={to} {...rest}>
      {children}
    </a>
  ),
}))

describe('DiscoverPage (/discover)', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
    mockUseSearch.mockReturnValue({})
  })

  it('renders MediBridge AI split consultation workspace with 1990 emergency notice', () => {
    mockUseIdentity.mockReturnValue({
      me: {
        kind: 'guest',
        roles: [],
        guestSessionId: 'guest-1',
        guestExpiresAt: '2026-12-07T12:00:00Z',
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
      isAuthenticated: false,
      isGuest: true,
      authMode: 'fallback',
      hasRole: () => false,
      canAccessPatientContent: true,
      canAccessSavedHistory: false,
      refreshIdentity: vi.fn().mockResolvedValue(undefined),
      openSignIn: vi.fn(),
      openSignUp: vi.fn(),
      signOut: vi.fn().mockResolvedValue(undefined),
    })

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })

    render(
      <QueryClientProvider client={queryClient}>
        <DiscoverPage />
      </QueryClientProvider>,
    )

    expect(
      screen.getByRole('heading', { name: 'MediBridge AI', level: 1 }),
    ).toBeTruthy()
    expect(screen.getByText(/Call 1990 \(Suwa Seriya\)/i)).toBeTruthy()
    expect(
      screen.getByRole('heading', { name: 'Your Health Summary' }),
    ).toBeTruthy()
  })
})
