import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  RouterProvider,
  createMemoryHistory,
  createRouter,
} from '@tanstack/react-router'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LandingPageRoute } from './landing-page'
import { routeTree } from '@/routeTree.gen'
import type * as AuthProviderModule from '@/features/auth/auth-provider'
import type * as ReactRouterModule from '@tanstack/react-router'
import type { IdentityContextValue } from '@/features/auth/auth-provider'

const mockUseIdentity = vi.fn<() => IdentityContextValue>()

vi.mock('@/features/auth/auth-provider', async (importOriginal) => {
  const actual = await importOriginal<typeof AuthProviderModule>()
  return {
    ...actual,
    useIdentity: () => mockUseIdentity(),
  }
})

vi.mock('@tanstack/react-devtools', () => ({
  TanStackDevtools: () => null,
}))

vi.mock('@tanstack/react-router-devtools', () => ({
  TanStackRouterDevtoolsPanel: () => null,
}))

vi.mock('@tanstack/react-router', async (importOriginal) => {
  const actual = await importOriginal<typeof ReactRouterModule>()
  return {
    ...actual,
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
  }
})

function buildIdentity(
  overrides: Partial<IdentityContextValue> = {},
): IdentityContextValue {
  return {
    me: {
      kind: 'guest',
      roles: [],
      guestSessionId: 'guest-1',
      guestExpiresAt: '2026-12-07T12:00:00Z',
      hasTransferableGuestSession: false,
      consent: {
        activeVersion: '1.0',
        acceptedVersion: null,
        isAccepted: false,
        acceptedAt: null,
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
    ...overrides,
  }
}

describe('LandingPageRoute (/landing-page)', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('renders marketing header with section anchors, CTAs, and unauthenticated sign-in controls', () => {
    mockUseIdentity.mockReturnValue(buildIdentity())

    render(<LandingPageRoute />)

    const header = screen.getByRole('banner')
    expect(header).toBeTruthy()
    expect(
      screen.getByRole('link', { name: /how it works/i }).getAttribute('href'),
    ).toBe('#how-it-works')
    expect(
      screen
        .getByRole('link', { name: /trust & safety/i })
        .getAttribute('href'),
    ).toBe('#trust-safety')
    expect(
      screen.getByRole('link', { name: /faq/i }).getAttribute('href'),
    ).toBe('#faq')

    expect(screen.getByRole('button', { name: /sign in/i })).toBeTruthy()
    expect(screen.getByRole('button', { name: /sign up/i })).toBeTruthy()
  })

  it('renders hero value proposition, primary/secondary CTAs, non-diagnostic micro-notice, and illustrative preview card', () => {
    mockUseIdentity.mockReturnValue(buildIdentity())

    render(<LandingPageRoute />)

    expect(screen.getByRole('heading', { level: 1 })).toBeTruthy()

    const discoveryLinks = screen.getAllByRole('link', {
      name: /start doctor discovery/i,
    })
    expect(discoveryLinks.length).toBeGreaterThanOrEqual(2)
    for (const link of discoveryLinks) {
      expect(link.getAttribute('href')).toBe('/')
    }

    const directoryLinks = screen.getAllByRole('link', {
      name: /browse directory/i,
    })
    expect(directoryLinks.length).toBeGreaterThanOrEqual(2)
    for (const link of directoryLinks) {
      expect(link.getAttribute('href')).toBe('/directory')
    }

    expect(
      screen.getByText(/non-diagnostic.*does not guarantee live/i),
    ).toBeTruthy()
    expect(screen.getByText(/illustrative example/i)).toBeTruthy()
    expect(screen.getAllByText(/Verified Profile/i).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Published Schedule/i).length).toBeGreaterThan(0)
  })

  it('renders trust strip, 3-step how-it-works, core capabilities, clinical governance, and 1990 emergency notice', () => {
    mockUseIdentity.mockReturnValue(buildIdentity())

    render(<LandingPageRoute />)

    expect(screen.getByRole('heading', { name: /how it works/i })).toBeTruthy()
    expect(
      screen.getByRole('heading', { name: /core capabilities/i }),
    ).toBeTruthy()
    expect(
      screen.getByRole('heading', { name: /clinical governance & safety/i }),
    ).toBeTruthy()

    expect(screen.getAllByText(/Specialty Navigation/i).length).toBeGreaterThan(
      0,
    )
    expect(screen.getAllByText(/Safety Gate/i).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Clinical Reviewer/i).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/1990 \(Suwa Seriya\)/i).length).toBeGreaterThan(
      0,
    )
    expect(
      screen.getAllByText(/general physician fallback/i).length,
    ).toBeGreaterThan(0)
    expect(
      screen.getByText(/general.*specialist.*Sri Lanka Medical Council/i),
    ).toBeTruthy()
  })

  it('expands and collapses FAQ accordion items interactively', () => {
    mockUseIdentity.mockReturnValue(buildIdentity())

    render(<LandingPageRoute />)

    const firstQuestion = screen.getByRole('button', {
      name: /does medibridge ai provide a medical diagnosis/i,
    })
    expect(firstQuestion.getAttribute('aria-expanded')).toBe('false')

    fireEvent.click(firstQuestion)
    expect(firstQuestion.getAttribute('aria-expanded')).toBe('true')
    expect(
      screen.getByText(
        /It is not a medical diagnosis or clinical consultation/i,
      ),
    ).toBeTruthy()

    fireEvent.click(firstQuestion)
    expect(firstQuestion.getAttribute('aria-expanded')).toBe('false')
  })

  it('renders final CTA band and footer links to /, /directory, and /history with clinical disclaimer', () => {
    mockUseIdentity.mockReturnValue(buildIdentity())

    render(<LandingPageRoute />)

    const footer = screen.getByRole('contentinfo')
    expect(footer).toBeTruthy()

    const historyLink = screen.getByRole('link', { name: /saved history/i })
    expect(historyLink.getAttribute('href')).toBe('/history')
    expect(
      screen.getByText(
        /not a substitute for professional clinical assessment/i,
      ),
    ).toBeTruthy()
  })

  it('omits AppShell and ConsentGate when rendered through the root router at /landing-page', async () => {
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
        return new Response(
          JSON.stringify({
            kind: 'guest',
            roles: [],
            guestSessionId: 'guest-1',
            guestExpiresAt: '2026-12-07T12:00:00Z',
            hasTransferableGuestSession: false,
            consent: {
              activeVersion: '1.0',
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

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })

    const router = createRouter({
      routeTree,
      history: createMemoryHistory({ initialEntries: ['/landing-page'] }),
      context: { queryClient },
    })

    render(
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    )

    await screen.findByRole('heading', { level: 1 })

    expect(
      screen.queryByRole('dialog', { name: /consent|disclaimer/i }),
    ).toBeNull()
    expect(screen.queryByTestId('consent-gate-modal')).toBeNull()
    expect(screen.queryByRole('navigation', { name: 'Primary' })).toBeNull()
  })
})
