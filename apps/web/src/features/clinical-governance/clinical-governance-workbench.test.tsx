import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

import { ClinicalGovernanceWorkbench } from './clinical-governance-workbench'
import type {
  ClinicalRulesetAuditEntry,
  ClinicalRulesetPayload,
  ClinicalRulesetRecord,
} from './types'
import { AuthProvider } from '@/features/auth/auth-provider'
import type { MeResponse } from '@/features/auth/types'
import type { Specialty } from '@/features/directory/types'

beforeAll(() => {
  if (typeof globalThis.ResizeObserver === 'undefined') {
    globalThis.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  }
})

const FORBIDDEN_JARGON =
  /\b(crawler_writer|pg_trgm|JSON|DSL|SQL|TTL|LLM|PII|CRUD|SHA256|pass1_lexical|pass2_structured|dev_allow_draft|approved_by|created_by|unverified_sourced|catalog_revisions|celery|app_user)\b/i

const SPECIALTIES: Specialty[] = [
  {
    id: 'spec-1',
    code: 'cardiology',
    nameI18n: { en: 'Cardiology' },
    isActive: true,
  },
  {
    id: 'spec-2',
    code: 'general_medicine',
    nameI18n: { en: 'General Medicine' },
    isActive: true,
  },
]

const BASE_PAYLOAD: ClinicalRulesetPayload = {
  version: '0.1.0-dev',
  red_flag_rules: [
    {
      rule_id: 'emg_cardiac_chest_pain',
      outcome: 'emergency',
      applies_to: 'both',
      priority: 950,
      clinical_category: 'cardiac_emergency',
      predicate: {
        any_of: [
          { phrase_any: ['chest pain', 'chest tightness'] },
          { field_in: { field: 'symptoms', values: ['chest_pain'] } },
        ],
      },
    },
    {
      rule_id: 'urg_dengue_warning',
      outcome: 'urgent_same_day',
      applies_to: 'both',
      priority: 820,
      clinical_category: 'dengue_warning_signs',
      predicate: {
        phrase_any: ['persistent vomiting', 'bleeding gums'],
      },
    },
  ],
  symptom_specialty_mappings: [
    {
      mapping_id: 'map_cardio_1',
      specialty_code: 'cardiology',
      weight: 'primary',
      phrases: ['palpitations', 'high blood pressure'],
      symptom_tags: ['palpitations'],
    },
    {
      mapping_id: 'map_gp_1',
      specialty_code: 'general_medicine',
      weight: 'primary',
      phrases: ['fever', 'fatigue'],
      symptom_tags: ['fever'],
    },
  ],
  clinical_copy: {
    emergency_default:
      'Please call 1990 (Suwa Seriya) immediately or go to the nearest Emergency Treatment Unit (ETU).',
    emergency_self_harm:
      'Please call 1926 (Sri Lanka National Mental Health Helpline) or 1990 (Suwa Seriya) right away.',
    urgent_same_day_banner:
      'Please visit a nearby OPD, ETU, or General Physician today.',
    prose_guardrail_fallback:
      'MediBridge AI does not provide medical diagnoses. Please consult a qualified doctor.',
    unreviewed_dev_notice:
      'Preview guidance — these safety and specialty rules have not yet been reviewed by a doctor.',
  },
}

const UPDATED_PAYLOAD: ClinicalRulesetPayload = {
  ...BASE_PAYLOAD,
  version: '1.1.0',
  clinical_copy: {
    ...BASE_PAYLOAD.clinical_copy,
    emergency_default:
      'Call 1990 (Suwa Seriya ambulance) right away or visit the nearest hospital ETU without delay.',
  },
}

const RULESETS_FIXTURE: ClinicalRulesetRecord[] = [
  {
    id: 'rs-in-review',
    version: '1.1.0',
    status: 'in_review',
    isActive: false,
    contentSha256: 'hash-110',
    payload: UPDATED_PAYLOAD,
    createdBy: 'reviewer-1',
    approvedBy: null,
    changeSummary: 'Clarified 1990 Suwa Seriya emergency instructions',
    createdAt: '2026-12-07T08:30:00Z',
    updatedAt: '2026-12-07T08:35:00Z',
    submittedAt: '2026-12-07T08:35:00Z',
    approvedAt: null,
    activatedAt: null,
    archivedAt: null,
  },
  {
    id: 'rs-seed',
    version: '0.1.0-dev',
    status: 'draft',
    isActive: true,
    contentSha256: 'hash-010',
    payload: BASE_PAYLOAD,
    createdBy: null,
    approvedBy: null,
    changeSummary: 'Initial preview clinical guidance',
    createdAt: '2026-12-06T08:00:00Z',
    updatedAt: '2026-12-06T08:00:00Z',
    submittedAt: null,
    approvedAt: null,
    activatedAt: '2026-12-06T08:00:00Z',
    archivedAt: null,
  },
]

const AUDIT_LOGS_FIXTURE: ClinicalRulesetAuditEntry[] = [
  {
    id: 'audit-1',
    rulesetId: 'rs-in-review',
    action: 'created_draft',
    actorUserId: 'reviewer-1',
    actorLabel: null,
    fromStatus: null,
    toStatus: 'draft',
    reason: 'Clarified 1990 Suwa Seriya emergency instructions',
    createdAt: '2026-12-07T08:30:00Z',
  },
  {
    id: 'audit-2',
    rulesetId: 'rs-in-review',
    action: 'submitted_for_review',
    actorUserId: 'reviewer-1',
    actorLabel: null,
    fromStatus: 'draft',
    toStatus: 'in_review',
    reason: 'Ready for second clinician check',
    createdAt: '2026-12-07T08:35:00Z',
  },
]

function makeReviewerMe(userId: string): MeResponse {
  return {
    kind: 'user',
    userId,
    clerkUserId: userId,
    role: 'clinical_reviewer',
    roles: ['clinical_reviewer'],
    isActive: true,
    guestSessionId: null,
    guestExpiresAt: null,
    hasTransferableGuestSession: false,
    consent: {
      activeVersion: '2026-04-v1',
      acceptedVersion: '2026-04-v1',
      isAccepted: true,
      acceptedAt: '2026-12-07T08:00:00Z',
    },
  }
}

function renderWorkbench() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  })

  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ClinicalGovernanceWorkbench />
      </AuthProvider>
    </QueryClientProvider>,
  )
}

function mockJsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('ClinicalGovernanceWorkbench', () => {
  it('blocks self-approval for the draft author, displays dev draft watermark, renders version diff, and uses plain English', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString()
      if (url.endsWith('/api/me')) {
        return mockJsonResponse(makeReviewerMe('reviewer-1'))
      }
      if (url.endsWith('/api/config')) {
        return mockJsonResponse({
          appEnv: 'dev',
          clerkPublishableKey: '',
          features: {
            discovery: true,
            manualDirectory: true,
            devAllowDraft: true,
          },
        })
      }
      if (url.endsWith('/api/catalog/specialties')) {
        return mockJsonResponse(SPECIALTIES)
      }
      if (url.endsWith('/api/safety/rulesets')) {
        return mockJsonResponse(RULESETS_FIXTURE)
      }
      if (url.includes('/audit-logs')) {
        return mockJsonResponse(AUDIT_LOGS_FIXTURE)
      }
      return mockJsonResponse({ detail: 'Not found' }, 404)
    })

    renderWorkbench()

    await expect(
      screen.findByRole('heading', { name: 'Clinical Guidance Governance' }),
    ).resolves.toBeDefined()

    // Preview draft-mode watermark is clearly shown once loaded
    await expect(
      screen.findByTestId('dev-draft-mode-watermark'),
    ).resolves.toBeDefined()

    // Self-approval prevention UX for reviewer-1 on their own in_review version
    await expect(
      screen.findByTestId('self-approval-blocked-notice'),
    ).resolves.toBeDefined()
    const approveButton = screen.getByRole('button', {
      name: /approve version/i,
    })
    expect((approveButton as HTMLButtonElement).disabled).toBe(true)

    // Compare Versions tab renders diff highlighting
    fireEvent.click(screen.getByRole('tab', { name: /compare versions/i }))
    const diffView = await screen.findByTestId('ruleset-diff-view')
    expect(
      within(diffView).getByText(/call 1990 \(suwa seriya ambulance\)/i),
    ).toBeDefined()

    // Governance History tab renders append-only audit log
    fireEvent.click(screen.getByRole('tab', { name: /governance history/i }))
    const auditLog = await screen.findByTestId('governance-audit-log')
    expect(within(auditLog).getAllByTestId('audit-log-entry')).toHaveLength(2)
    expect(within(auditLog).getByText('Draft Created')).toBeDefined()
    expect(within(auditLog).getByText('Submitted for Review')).toBeDefined()

    // Zero engineering jargon anywhere in rendered UI
    expect(document.body.textContent).not.toMatch(FORBIDDEN_JARGON)
  })

  it('allows a distinct Clinical Reviewer to approve and then activate an in-review ruleset', async () => {
    let rulesetsState = structuredClone(RULESETS_FIXTURE)

    const fetchMock = vi
      .spyOn(globalThis, 'fetch')
      .mockImplementation(async (input, init) => {
        const url = typeof input === 'string' ? input : input.toString()
        const method = init?.method ?? 'GET'

        if (url.endsWith('/api/me')) {
          return mockJsonResponse(makeReviewerMe('reviewer-2'))
        }
        if (url.endsWith('/api/config')) {
          return mockJsonResponse({
            appEnv: 'dev',
            clerkPublishableKey: '',
            features: {
              discovery: true,
              manualDirectory: true,
              devAllowDraft: false,
            },
          })
        }
        if (url.endsWith('/api/catalog/specialties')) {
          return mockJsonResponse(SPECIALTIES)
        }
        if (url.endsWith('/api/safety/rulesets') && method === 'GET') {
          return mockJsonResponse(rulesetsState)
        }
        if (url.includes('/audit-logs')) {
          return mockJsonResponse(AUDIT_LOGS_FIXTURE)
        }
        if (url.endsWith('/api/safety/rulesets/rs-in-review/approve')) {
          rulesetsState = rulesetsState.map((item) =>
            item.id === 'rs-in-review'
              ? {
                  ...item,
                  status: 'approved',
                  approvedBy: 'reviewer-2',
                  approvedAt: '2026-12-07T09:00:00Z',
                }
              : item,
          )
          return mockJsonResponse(rulesetsState[0])
        }
        if (url.endsWith('/api/safety/rulesets/rs-in-review/activate')) {
          rulesetsState = rulesetsState.map((item) =>
            item.id === 'rs-in-review'
              ? {
                  ...item,
                  status: 'active',
                  isActive: true,
                  activatedAt: '2026-12-07T09:05:00Z',
                }
              : {
                  ...item,
                  status: 'archived',
                  isActive: false,
                  archivedAt: '2026-12-07T09:05:00Z',
                },
          )
          return mockJsonResponse(rulesetsState[0])
        }
        return mockJsonResponse({ detail: 'Not found' }, 404)
      })

    renderWorkbench()

    const approveButton = await screen.findByRole('button', {
      name: /approve version/i,
    })
    expect((approveButton as HTMLButtonElement).disabled).toBe(false)
    expect(screen.queryByTestId('self-approval-blocked-notice')).toBeNull()

    fireEvent.click(approveButton)

    const activateButton = await screen.findByRole('button', {
      name: /activate \(make live\)/i,
    })
    expect((activateButton as HTMLButtonElement).disabled).toBe(false)

    fireEvent.click(activateButton)

    await waitFor(() => {
      expect(screen.getByRole('status').textContent).toMatch(
        /now live for all patient consultations/i,
      )
    })

    expect(
      fetchMock.mock.calls.some(([url]) =>
        String(url).endsWith('/api/safety/rulesets/rs-in-review/approve'),
      ),
    ).toBe(true)
    expect(
      fetchMock.mock.calls.some(([url]) =>
        String(url).endsWith('/api/safety/rulesets/rs-in-review/activate'),
      ),
    ).toBe(true)
  })

  it('creates a new draft version from the plain-English editor and submits it for review', async () => {
    let rulesetsState: ClinicalRulesetRecord[] = [RULESETS_FIXTURE[1]]

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString()
      const method = init?.method ?? 'GET'

      if (url.endsWith('/api/me')) {
        return mockJsonResponse(makeReviewerMe('reviewer-1'))
      }
      if (url.endsWith('/api/config')) {
        return mockJsonResponse({
          appEnv: 'dev',
          clerkPublishableKey: '',
          features: {
            discovery: true,
            manualDirectory: true,
            devAllowDraft: true,
          },
        })
      }
      if (url.endsWith('/api/catalog/specialties')) {
        return mockJsonResponse(SPECIALTIES)
      }
      if (url.endsWith('/api/safety/rulesets') && method === 'GET') {
        return mockJsonResponse(rulesetsState)
      }
      if (url.endsWith('/api/safety/rulesets') && method === 'POST') {
        const body = JSON.parse(String(init?.body ?? '{}')) as {
          payload: ClinicalRulesetPayload
          changeSummary?: string
        }
        const created: ClinicalRulesetRecord = {
          id: 'rs-new',
          version: body.payload.version,
          status: 'draft',
          isActive: false,
          contentSha256: 'hash-new',
          payload: body.payload,
          createdBy: 'reviewer-1',
          approvedBy: null,
          changeSummary: body.changeSummary ?? null,
          createdAt: '2026-12-07T09:10:00Z',
          updatedAt: '2026-12-07T09:10:00Z',
          submittedAt: null,
          approvedAt: null,
          activatedAt: null,
          archivedAt: null,
        }
        rulesetsState = [created, ...rulesetsState]
        return mockJsonResponse(created, 201)
      }
      if (url.endsWith('/api/safety/rulesets/rs-new/submit')) {
        rulesetsState = rulesetsState.map((item) =>
          item.id === 'rs-new'
            ? {
                ...item,
                status: 'in_review',
                submittedAt: '2026-12-07T09:12:00Z',
              }
            : item,
        )
        return mockJsonResponse(rulesetsState[0])
      }
      if (url.includes('/audit-logs')) {
        return mockJsonResponse([])
      }
      return mockJsonResponse({ detail: 'Not found' }, 404)
    })

    renderWorkbench()

    await screen.findByTestId('ruleset-version-item-0.1.0-dev')
    const newDraftButton = screen.getByRole('button', {
      name: /new draft version/i,
    })
    fireEvent.click(newDraftButton)

    const versionInput = await screen.findByLabelText(/version number/i)
    fireEvent.change(versionInput, { target: { value: '1.2.0' } })

    const summaryInput = screen.getByLabelText(/summary of clinical changes/i)
    fireEvent.change(summaryInput, {
      target: { value: 'Updated Sri Lanka emergency guidance wording' },
    })

    fireEvent.click(screen.getByRole('button', { name: /save new draft/i }))

    const submitButton = await screen.findByRole('button', {
      name: /submit for review/i,
    })
    fireEvent.click(submitButton)

    await waitFor(() => {
      expect(screen.getByRole('status').textContent).toMatch(
        /submitted for clinical peer review/i,
      )
    })
  })
})
