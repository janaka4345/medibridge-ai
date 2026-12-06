import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AdminCatalogPage } from './admin-catalog-page'

const FORBIDDEN_JARGON = /\b(LLM|PII|DB|schema|token|TTL|CRUD|API)\b/i

function renderAdminCatalog() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <AdminCatalogPage />
    </QueryClientProvider>,
  )
}

const SPECIALTIES = [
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

const DOCTOR_LIST = [
  {
    id: 'doc-1',
    canonicalName: 'Dr. Kasun Bandara',
    normalizedName: 'kasun bandara',
    title: 'Visiting Cardiologist',
    qualificationsText: 'MBBS, MD',
    photoUrl: null,
    slmcNumber: null,
    slmcRegisterType: null,
    verificationStatus: 'unverified_sourced',
    effectiveVerificationStatus: 'unverified_sourced',
    verificationBadgeLabel: 'Unverified — sourced from Ninewells Hospital',
    verifiedAt: null,
    verifiedByUserId: null,
    verificationMethod: null,
    verificationExpiresAt: null,
    publicationStatus: 'active',
    mergedIntoDoctorId: null,
    specialties: [{ specialty: SPECIALTIES[0], isPrimary: true }],
    affiliations: [],
  },
]

describe('AdminCatalogPage', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('validates required fields on Add Doctor, Verify SLMC, and Opt-Out Removal forms in plain English', async () => {
    const captured: {
      created: Record<string, unknown> | null
      verified: Record<string, unknown> | null
      suppressed: Record<string, unknown> | null
    } = {
      created: null,
      verified: null,
      suppressed: null,
    }

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString()
      if (url === '/api/catalog/specialties') {
        return new Response(JSON.stringify(SPECIALTIES), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url.startsWith('/api/catalog/admin/doctors') && !init?.method) {
        return new Response(JSON.stringify(DOCTOR_LIST), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url === '/api/catalog/admin/hospitals') {
        return new Response(JSON.stringify([]), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url === '/api/catalog/admin/doctors' && init?.method === 'POST') {
        captured.created = JSON.parse(String(init.body)) as Record<
          string,
          unknown
        >
        return new Response(
          JSON.stringify({
            ...DOCTOR_LIST[0],
            id: 'doc-new',
            canonicalName: captured.created.canonicalName,
          }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (
        url === '/api/catalog/admin/doctors/doc-1/verify' &&
        init?.method === 'POST'
      ) {
        captured.verified = JSON.parse(String(init.body)) as Record<
          string,
          unknown
        >
        return new Response(
          JSON.stringify({
            ...DOCTOR_LIST[0],
            slmcNumber: captured.verified.slmcNumber,
            verificationStatus: 'specialist_verified',
            effectiveVerificationStatus: 'specialist_verified',
            verificationBadgeLabel: 'Verified Specialist (SLMC)',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      if (
        url === '/api/catalog/admin/doctors/doc-1/suppress-opt-out' &&
        init?.method === 'POST'
      ) {
        captured.suppressed = JSON.parse(String(init.body)) as Record<
          string,
          unknown
        >
        return new Response(
          JSON.stringify({
            ...DOCTOR_LIST[0],
            publicationStatus: 'suppressed_opt_out',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        )
      }
      throw new Error(`Unexpected fetch: ${url}`)
    })

    const { container } = renderAdminCatalog()
    expect(await screen.findByText('Dr. Kasun Bandara')).toBeTruthy()
    expect(container.textContent).not.toMatch(FORBIDDEN_JARGON)

    // 1. Add Doctor form validation
    fireEvent.click(screen.getByRole('button', { name: /add doctor/i }))
    fireEvent.click(screen.getByRole('button', { name: /create doctor/i }))

    expect(await screen.findByText(/please enter the doctor/i)).toBeTruthy()
    expect(captured.created).toBeNull()

    fireEvent.change(screen.getByLabelText(/full name/i), {
      target: { value: 'Dr. Chamara Silva' },
    })
    fireEvent.change(screen.getByLabelText(/primary specialty/i), {
      target: { value: 'cardiology' },
    })
    fireEvent.click(screen.getByRole('button', { name: /create doctor/i }))

    await waitFor(() => {
      expect(captured.created).not.toBeNull()
    })
    expect(captured.created?.canonicalName).toBe('Dr. Chamara Silva')

    // 2. Verify SLMC form validation
    fireEvent.click(screen.getByRole('button', { name: /verify slmc/i }))
    fireEvent.click(
      screen.getByRole('button', { name: /confirm verification/i }),
    )
    expect(
      await screen.findByText(/valid slmc registration number/i),
    ).toBeTruthy()
    expect(captured.verified).toBeNull()

    fireEvent.change(screen.getByLabelText(/slmc registration number/i), {
      target: { value: 'SLMC-SPEC-8888' },
    })
    fireEvent.click(
      screen.getByRole('button', { name: /confirm verification/i }),
    )
    await waitFor(() => {
      expect(captured.verified).not.toBeNull()
    })
    expect(captured.verified?.slmcNumber).toBe('SLMC-SPEC-8888')

    // 3. Opt-Out Removal form validation
    fireEvent.click(screen.getByRole('button', { name: /opt-out removal/i }))
    fireEvent.click(
      screen.getByRole('button', { name: /confirm opt-out removal/i }),
    )
    expect(
      await screen.findByText(/reason for this opt-out removal/i),
    ).toBeTruthy()
    expect(captured.suppressed).toBeNull()

    fireEvent.change(screen.getByLabelText(/reason for removal/i), {
      target: { value: 'Doctor requested PDPA opt-out in writing' },
    })
    fireEvent.click(
      screen.getByRole('button', { name: /confirm opt-out removal/i }),
    )
    await waitFor(() => {
      expect(captured.suppressed).not.toBeNull()
    })
    expect(captured.suppressed?.reason).toBe(
      'Doctor requested PDPA opt-out in writing',
    )
  })

  it('shows Access restricted when the backend returns 403', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString()
      if (url === '/api/catalog/specialties') {
        return new Response(JSON.stringify(SPECIALTIES), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      return new Response(
        JSON.stringify({ detail: 'Catalog administrator role required' }),
        { status: 403, headers: { 'Content-Type': 'application/json' } },
      )
    })

    renderAdminCatalog()
    expect(await screen.findByText(/access restricted/i)).toBeTruthy()
  })
})
