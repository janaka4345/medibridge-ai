import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { DiscoveryWorkspace } from './discovery-workspace'
import type { IdentityContextValue } from '@/features/auth/auth-provider'

const FORBIDDEN_JARGON = /\b(LLM|PII|DB|schema|token|TTL|CRUD|SSE|LangGraph)\b/i

const mockUseIdentity = vi.fn<() => IdentityContextValue>()
const mockNavigate = vi.fn()

vi.mock('@/features/auth/auth-provider', () => ({
  useIdentity: () => mockUseIdentity(),
}))

vi.mock('@tanstack/react-router', () => ({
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
    const params = new URLSearchParams()
    if (search) {
      for (const [k, v] of Object.entries(search)) {
        if (v) params.set(k, v)
      }
    }
    const qs = params.toString()
    return (
      <a href={qs ? `${to}?${qs}` : to} {...rest}>
        {children}
      </a>
    )
  },
  useNavigate: () => mockNavigate,
}))

function createIdentity(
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
    ...overrides,
  }
}

function makeSseResponse(events: Array<object | '[DONE]'>): Response {
  const body = events
    .map((evt) =>
      evt === '[DONE]'
        ? 'data: [DONE]\n\n'
        : `data: ${JSON.stringify(evt)}\n\n`,
    )
    .join('')
  return new Response(body, {
    status: 200,
    headers: {
      'Content-Type': 'text/event-stream',
      'x-vercel-ai-ui-message-stream': 'v1',
    },
  })
}

function renderWorkspace() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <DiscoveryWorkspace />
    </QueryClientProvider>,
  )
}

describe('DiscoveryWorkspace', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('streams routine discovery results, submits editable Structured Intake PATCH, and opens external redirect modal', async () => {
    mockUseIdentity.mockReturnValue(createIdentity())

    const fetchSpy = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        makeSseResponse([
          {
            type: 'data-safety',
            data: {
              outcome: 'routine',
              ruleset_version: '0.1.0-dev',
              watermark_unreviewed: false,
              unreviewed_notice: null,
              escalation_copy: null,
              hotline: null,
              allow_continue: true,
              matched_rule_ids: [],
              fail_closed: false,
            },
          },
          {
            type: 'data-intake',
            data: {
              intake: {
                age_band: 'adult_18_to_64',
                severity: 'mild',
                onset: 'gradual',
                duration_hours: 72,
                is_pregnant: 'unknown',
                symptoms: ['skin_rash'],
                district: 'Colombo',
                city: null,
                day_of_week: null,
                verified_only: false,
              },
              editable: true,
              clarification_turns_used: 0,
            },
          },
          {
            type: 'data-specialties',
            data: {
              items: [
                {
                  specialty_code: 'dermatology',
                  specialty_id: 'spec-derm',
                  display_name: 'Dermatology',
                  weight: 'primary',
                  matched_mapping_ids: ['m1'],
                  boosted_by_demographics: false,
                  is_fallback: false,
                },
                {
                  specialty_code: 'general_medicine',
                  specialty_id: 'spec-gp',
                  display_name: 'General Medicine',
                  weight: 'secondary',
                  matched_mapping_ids: [],
                  boosted_by_demographics: false,
                  is_fallback: true,
                },
              ],
              fallback_included: true,
              uncertainty_note:
                'These specialties are non-diagnostic suggestions.',
            },
          },
          {
            type: 'data-shortlist',
            data: {
              doctors: [
                {
                  doctor_id: 'doc-1',
                  canonical_name: 'Dr. Nimali Perera',
                  title: 'Consultant Dermatologist',
                  qualifications_text: 'MBBS, MD',
                  verification_status: 'specialist_verified',
                  verification_badge_label: 'Verified Specialist (SLMC)',
                  specialty_codes: ['dermatology'],
                  nearest_distance_km: 3.5,
                  affiliations: [
                    {
                      hospital_id: 'hosp-1',
                      hospital_name: 'Asiri Central Hospital',
                      branch_name: 'Colombo 10',
                      city: 'Colombo',
                      district: 'Colombo',
                      distance_km: 3.5,
                      booking_url: 'https://asirihealth.com/channeling',
                      source_label: 'Asiri Health',
                      schedules: [
                        {
                          schedule_id: 'sched-1',
                          day_of_week: 2,
                          start_time: '16:30:00',
                          end_time: '18:30:00',
                          fee_min_lkr: 3500,
                          fee_max_lkr: 4000,
                          booking_url: 'https://asirihealth.com/channeling',
                          source_url: 'https://asirihealth.com',
                          last_observed_at: '2026-12-01T08:00:00Z',
                          freshness: 'fresh',
                          is_stale: false,
                        },
                      ],
                      schedule_notice: null,
                    },
                  ],
                },
              ],
              total: 1,
              applied_radius_km: 15,
              used_district_fallback: false,
            },
          },
          { type: 'text-start', id: 't1' },
          {
            type: 'text-delta',
            id: 't1',
            delta: 'Relevant specialties include Dermatology.',
          },
          { type: 'text-end', id: 't1' },
          '[DONE]',
        ]),
      )
      .mockResolvedValueOnce(
        makeSseResponse([
          {
            type: 'data-safety',
            data: {
              outcome: 'routine',
              allow_continue: true,
            },
          },
          {
            type: 'data-intake',
            data: {
              intake: {
                age_band: 'adult_18_to_64',
                severity: 'mild',
                onset: 'gradual',
                duration_hours: 72,
                is_pregnant: 'unknown',
                symptoms: ['skin_rash', 'itching'],
                district: 'Kandy',
                city: null,
                day_of_week: null,
                verified_only: false,
              },
              editable: true,
              clarification_turns_used: 0,
            },
          },
          { type: 'text-start', id: 't2' },
          {
            type: 'text-delta',
            id: 't2',
            delta: 'Updated suggestions for Kandy.',
          },
          { type: 'text-end', id: 't2' },
          '[DONE]',
        ]),
      )

    const { container } = renderWorkspace()

    // Send a routine symptom message
    const input = screen.getByPlaceholderText(/describe your symptoms/i)
    fireEvent.change(input, {
      target: { value: 'I have an itchy skin rash in Colombo for 3 days' },
    })
    fireEvent.click(screen.getByRole('button', { name: /^send$/i }))

    expect(
      await screen.findByText('Relevant specialties include Dermatology.'),
    ).toBeTruthy()
    expect(screen.getByText('Dr. Nimali Perera')).toBeTruthy()
    expect(screen.getByText('Verified Specialist (SLMC)')).toBeTruthy()
    expect(screen.getByText('Skin rash')).toBeTruthy()
    expect(container.textContent).not.toMatch(FORBIDDEN_JARGON)

    // Edit health summary: add symptom and change district -> PATCH /intake
    const addSymptomInput = screen.getByPlaceholderText(/add symptom/i)
    fireEvent.change(addSymptomInput, { target: { value: 'itching' } })
    fireEvent.click(screen.getByRole('button', { name: /add symptom/i }))

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledTimes(2)
    })
    const [patchUrl, patchInit] = fetchSpy.mock.calls[1]
    expect(String(patchUrl)).toMatch(/\/api\/discovery\/threads\/.+\/intake$/)
    expect(patchInit?.method).toBe('PATCH')
    expect(JSON.parse(String(patchInit?.body))).toMatchObject({
      symptoms: ['skin_rash', 'itching'],
    })

    // Open external redirect modal
    fireEvent.click(
      screen.getByRole('button', { name: /book on hospital site/i }),
    )
    expect(
      await screen.findByRole('dialog', { name: /leaving medibridge ai/i }),
    ).toBeTruthy()
  })

  it('renders full-workbench 1990/ETU emergency takeover and blocks routine doctor shortlist', async () => {
    mockUseIdentity.mockReturnValue(createIdentity())

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      makeSseResponse([
        {
          type: 'data-safety',
          data: {
            outcome: 'emergency',
            ruleset_version: '0.1.0-dev',
            escalation_copy:
              'Severe chest pain can be life-threatening. Call 1990 Suwa Seriya immediately.',
            hotline: '1990',
            allow_continue: false,
            matched_rule_ids: ['rf_chest_pain'],
            fail_closed: false,
          },
        },
        {
          type: 'text-start',
          id: 't1',
        },
        {
          type: 'text-delta',
          id: 't1',
          delta:
            'Severe chest pain can be life-threatening. Call 1990 Suwa Seriya immediately.',
        },
        { type: 'text-end', id: 't1' },
        '[DONE]',
      ]),
    )

    renderWorkspace()

    const input = screen.getByPlaceholderText(/describe your symptoms/i)
    fireEvent.change(input, {
      target: { value: 'I have severe crushing chest pain and sweating' },
    })
    fireEvent.click(screen.getByRole('button', { name: /^send$/i }))

    const emergencyRegion = await screen.findByRole('alert', {
      name: /urgent safety notice/i,
    })
    expect(emergencyRegion).toBeTruthy()
    expect(
      screen
        .getByRole('link', { name: /call 1990 suwa seriya/i })
        .getAttribute('href'),
    ).toBe('tel:1990')
    expect(screen.getByText(/emergency treatment unit/i)).toBeTruthy()
    // Routine shortlist must NOT be rendered
    expect(screen.queryByText(/all suggested specialties/i)).toBeNull()
  })

  it('renders plain-English degraded banner with 1-click pre-filtered manual directory handoff', async () => {
    mockUseIdentity.mockReturnValue(createIdentity())

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      makeSseResponse([
        {
          type: 'data-safety',
          data: { outcome: 'routine', allow_continue: true },
        },
        {
          type: 'data-degraded',
          data: {
            reason: 'model_unavailable',
            message:
              'Our conversational assistant is temporarily unavailable. You can still search our doctor directory directly.',
            manual_search_available: true,
            suggested_specialty_codes: ['dermatology'],
            suggested_district: 'Colombo',
          },
        },
        '[DONE]',
      ]),
    )

    renderWorkspace()

    const input = screen.getByPlaceholderText(/describe your symptoms/i)
    fireEvent.change(input, { target: { value: 'skin rash in Colombo' } })
    fireEvent.click(screen.getByRole('button', { name: /^send$/i }))

    const banner = await screen.findByTestId('degraded-banner')
    expect(banner.textContent).toMatch(/temporarily unavailable/i)
    const directoryLink = screen.getByRole('link', {
      name: /search doctor directory/i,
    })
    expect(directoryLink.getAttribute('href')).toBe(
      '/directory?specialty=dermatology&district=Colombo',
    )
  })

  it('sizes the chat message list to its own content so the chat input is not pushed down by a tall doctor list', () => {
    mockUseIdentity.mockReturnValue(createIdentity())

    renderWorkspace()

    const messageList = screen.getByTestId('chat-message-list')
    const input = screen.getByPlaceholderText(/describe your symptoms/i)
    const chatForm = input.closest('form')

    expect(messageList.className).not.toMatch(/\bflex-1\b/)
    expect(chatForm).not.toBeNull()
    expect(messageList.nextElementSibling).toBe(chatForm)
  })
})
