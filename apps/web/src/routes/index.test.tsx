import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { HomePage } from './index'
import type { IdentityContextValue } from '@/features/auth/auth-provider'

const mockUseIdentity = vi.fn<() => IdentityContextValue>()

vi.mock('@/features/auth/auth-provider', () => ({
  useIdentity: () => mockUseIdentity(),
}))

vi.mock('@tanstack/react-router', () => ({
  createFileRoute: () => (options: Record<string, unknown>) => options,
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

function createGuestIdentity(): IdentityContextValue {
  return {
    me: {
      kind: 'anonymous',
      roles: [],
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
    isGuest: false,
    authMode: 'fallback',
    hasRole: () => false,
    canAccessPatientContent: true,
    canAccessSavedHistory: false,
    refreshIdentity: vi.fn().mockResolvedValue(undefined),
    openSignIn: vi.fn(),
    openSignUp: vi.fn(),
    signOut: vi.fn().mockResolvedValue(undefined),
  }
}

describe('HomePage public landing page (/)', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('renders all 7 sections, CTAs to /discover and /directory, illustrative label, 1990 notice, and no ConsentGate', () => {
    mockUseIdentity.mockReturnValue(createGuestIdentity())

    const { container } = render(<HomePage />)

    // Ungated: no ConsentGate on /
    expect(
      screen.queryByRole('region', { name: /before you begin/i }),
    ).toBeNull()

    // Marketing header navigation & auth controls
    const header = screen.getByRole('banner')
    expect(
      header.querySelector('a[href="#how-it-works"]')?.textContent,
    ).toMatch(/how it works/i)
    expect(
      header.querySelector('a[href="#trust-safety"]')?.textContent,
    ).toMatch(/trust & safety/i)
    expect(header.querySelector('a[href="#faq"]')?.textContent).toMatch(/faq/i)
    expect(screen.getByRole('button', { name: /sign in/i })).toBeTruthy()
    expect(screen.getByRole('button', { name: /sign up/i })).toBeTruthy()

    // Section 1: Hero, primary/secondary CTAs, micro-notice, illustrative preview
    expect(screen.getByRole('heading', { level: 1 })).toBeTruthy()
    const startLinks = screen.getAllByRole('link', {
      name: /start doctor discovery/i,
    })
    expect(startLinks.length).toBeGreaterThanOrEqual(2)
    for (const link of startLinks) {
      expect(link.getAttribute('href')).toBe('/discover')
    }

    const directoryLinks = screen.getAllByRole('link', {
      name: /browse directory/i,
    })
    expect(directoryLinks.length).toBeGreaterThanOrEqual(2)
    for (const link of directoryLinks) {
      expect(link.getAttribute('href')).toBe('/directory')
    }

    expect(screen.getByText(/illustrative example/i)).toBeTruthy()
    expect(screen.getByText(/non-diagnostic guidance only/i)).toBeTruthy()

    // Section 2: Trust & Provenance Strip
    expect(
      screen.getByRole('heading', { name: /slmc-verified profiles/i }),
    ).toBeTruthy()
    expect(
      screen.getByRole('heading', { name: /clinician-reviewed mappings/i }),
    ).toBeTruthy()

    // Section 3: How It Works (3 steps)
    expect(
      screen.getByRole('heading', { name: /how it works/i }),
    ).toBeTruthy()
    expect(screen.getByText(/describe your concern in plain english/i)).toBeTruthy()

    // Section 4: Core Capabilities
    expect(
      screen.getByRole('heading', { name: /built for clarity and clinical accountability/i }),
    ).toBeTruthy()
    expect(
      screen.getAllByText(/general physician fallback/i).length,
    ).toBeGreaterThanOrEqual(1)

    // Section 5: Clinical Governance & Safety + 1990 Suwa Seriya notice
    expect(
      screen.getByRole('heading', { name: /clinical governance & safety/i }),
    ).toBeTruthy()
    const emergencyLink = screen.getByRole('link', { name: /1990/i })
    expect(emergencyLink.getAttribute('href')).toBe('tel:1990')

    // Section 6: FAQ accessible accordion
    const faqButton = screen.getByRole('button', {
      name: /how are doctor profiles verified with the slmc/i,
    })
    expect(faqButton.getAttribute('aria-expanded')).toBe('false')
    fireEvent.click(faqButton)
    expect(faqButton.getAttribute('aria-expanded')).toBe('true')

    // Section 7: Footer with /discover, /directory, /history links
    const footer = screen.getByRole('contentinfo')
    expect(footer.querySelector('a[href="/discover"]')).toBeTruthy()
    expect(footer.querySelector('a[href="/directory"]')).toBeTruthy()
    expect(footer.querySelector('a[href="/history"]')).toBeTruthy()

    // Glossary compliance: avoid prohibited terms
    const pageText = container.textContent
    expect(pageText).not.toMatch(
      /\b(symptom checker|medical advice|live slot|bookable appointment|real-time availability|AI triage)\b/i,
    )
  })

  it('shows authenticated role badge and sign out in the marketing header without blocking visitors', () => {
    mockUseIdentity.mockReturnValue({
      ...createGuestIdentity(),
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
      isAuthenticated: true,
    })

    render(<HomePage />)

    expect(screen.getByTestId('user-role-badge').textContent).toBe('Patient')
    expect(screen.getByRole('button', { name: /sign out/i })).toBeTruthy()
  })
})
