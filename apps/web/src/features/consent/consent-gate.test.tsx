import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ConsentGate } from './consent-gate'
import { AuthProvider } from '@/features/auth/auth-provider'
import { apiFetch } from '@/lib/api-client'

const FORBIDDEN_JARGON = /\b(LLM|PII|DB|schema|token|TTL)\b/i

function renderConsentFlow() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ConsentGate />
      </AuthProvider>
    </QueryClientProvider>,
  )
}

describe('ConsentGate', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('shows plain-English notice on first visit, requires both checkboxes, and unlocks after POST /api/consent', async () => {
    let accepted = false
    let postedBody: Record<string, unknown> | null = null

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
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
            guestSessionId: '11111111-1111-1111-1111-111111111111',
            guestExpiresAt: '2026-12-05T10:00:00Z',
            roles: [],
            consent: {
              activeVersion: '2026-12-01',
              acceptedVersion: accepted ? '2026-12-01' : null,
              isAccepted: accepted,
              acceptedAt: accepted ? '2026-12-04T10:00:00Z' : null,
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url === '/api/consent' && init?.method === 'POST') {
        postedBody = JSON.parse(String(init.body)) as Record<string, unknown>
        accepted = true
        return new Response(
          JSON.stringify({
            activeVersion: '2026-12-01',
            acceptedVersion: '2026-12-01',
            isAccepted: true,
            acceptedAt: '2026-12-04T10:00:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      throw new Error(`Unexpected fetch: ${url}`)
    })

    renderConsentFlow()

    const gate = await screen.findByRole('region', {
      name: /before you begin/i,
    })
    expect(gate.textContent).not.toMatch(FORBIDDEN_JARGON)

    const submitButton = screen.getByRole('button', {
      name: /i understand and continue/i,
    })
    expect(submitButton.hasAttribute('disabled')).toBe(true)

    const checkboxes = screen.getAllByRole('checkbox')
    expect(checkboxes).toHaveLength(2)

    fireEvent.click(checkboxes[0])
    expect(submitButton.hasAttribute('disabled')).toBe(true)

    fireEvent.click(checkboxes[1])
    expect(submitButton.hasAttribute('disabled')).toBe(false)

    fireEvent.click(submitButton)

    await waitFor(() => {
      expect(
        screen.queryByRole('region', { name: /before you begin/i }),
      ).toBeNull()
    })

    expect(postedBody).toEqual({
      consentVersion: '2026-12-01',
      disclaimerAccepted: true,
      healthContextAccepted: true,
    })
  })

  it('re-opens the consent gate and refreshes activeVersion when any API call returns 428 Precondition Required', async () => {
    let activeVersion = '2026-12-01'
    let acceptedVersion: string | null = '2026-12-01'
    let postedBody: Record<string, unknown> | null = null

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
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
            guestSessionId: '11111111-1111-1111-1111-111111111111',
            guestExpiresAt: '2026-12-05T10:00:00Z',
            roles: [],
            consent: {
              activeVersion,
              acceptedVersion,
              isAccepted: acceptedVersion === activeVersion,
              acceptedAt: '2026-12-04T09:00:00Z',
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url === '/api/consent/verify') {
        activeVersion = '2027-01-01'
        return new Response(
          JSON.stringify({ detail: 'Active consent is required.' }),
          { status: 428, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (url === '/api/consent' && init?.method === 'POST') {
        postedBody = JSON.parse(String(init.body)) as Record<string, unknown>
        acceptedVersion = activeVersion
        return new Response(
          JSON.stringify({
            activeVersion,
            acceptedVersion,
            isAccepted: true,
            acceptedAt: '2026-12-04T11:00:00Z',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      throw new Error(`Unexpected fetch: ${url}`)
    })

    renderConsentFlow()

    await waitFor(() => {
      expect(
        screen.queryByRole('region', { name: /before you begin/i }),
      ).toBeNull()
    })

    await act(async () => {
      await apiFetch('/api/consent/verify')
    })

    expect(
      await screen.findByRole('region', { name: /before you begin/i }),
    ).toBeTruthy()
    expect(await screen.findByText(/2027-01-01/)).toBeTruthy()

    const checkboxes = screen.getAllByRole('checkbox')
    fireEvent.click(checkboxes[0])
    fireEvent.click(checkboxes[1])
    fireEvent.click(
      screen.getByRole('button', { name: /i understand and continue/i }),
    )

    await waitFor(() => {
      expect(
        screen.queryByRole('region', { name: /before you begin/i }),
      ).toBeNull()
    })

    expect(postedBody).toEqual({
      consentVersion: '2027-01-01',
      disclaimerAccepted: true,
      healthContextAccepted: true,
    })
  })
})
