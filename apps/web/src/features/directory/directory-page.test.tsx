import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { DirectoryPage } from './directory-page'

function renderDirectory() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <DirectoryPage />
    </QueryClientProvider>,
  )
}

const SAMPLE_SPECIALTIES = [
  {
    id: 'spec-card',
    code: 'cardiology',
    nameI18n: { en: 'Cardiology' },
    isActive: true,
  },
  {
    id: 'spec-paed',
    code: 'paediatrics',
    nameI18n: { en: 'Paediatrics' },
    isActive: true,
  },
]

const SAMPLE_HOSPITALS = [
  {
    id: 'hosp-durdans',
    nameI18n: { en: 'Durdans Hospital' },
    branchName: 'Colombo 03',
    address: '3 Alfred Place, Colombo 00300',
    city: 'Colombo',
    district: 'Colombo',
    province: 'Western',
    latitude: 6.9022,
    longitude: 79.8529,
    phone: '+94 11 214 0000',
    websiteUrl: 'https://www.durdans.com',
    defaultBookingUrl: 'https://www.durdans.com/channeling',
    isActive: true,
  },
]

const SAMPLE_SEARCH_RESPONSE = {
  items: [
    {
      nearestDistanceKm: null,
      matchedPrimarySpecialty: true,
      bestScheduleFreshness: 'fresh',
      doctor: {
        id: 'doc-ruwan',
        canonicalName: 'Dr. Ruwan Jayawardena',
        normalizedName: 'ruwan jayawardena',
        title: 'Consultant Cardiologist',
        qualificationsText: 'MBBS (Colombo), MD (Medicine)',
        photoUrl: null,
        slmcNumber: 'SLMC-SPEC-1001',
        slmcRegisterType: 'specialist',
        verificationStatus: 'specialist_verified',
        effectiveVerificationStatus: 'specialist_verified',
        verificationBadgeLabel: 'Verified Specialist (SLMC)',
        verifiedAt: '2026-12-01T10:00:00Z',
        verifiedByUserId: null,
        verificationMethod: 'manual_slmc_lookup',
        verificationExpiresAt: null,
        publicationStatus: 'active',
        mergedIntoDoctorId: null,
        specialties: [
          {
            specialty: SAMPLE_SPECIALTIES[0],
            isPrimary: true,
          },
        ],
        affiliations: [
          {
            id: 'aff-1',
            doctorId: 'doc-ruwan',
            hospital: SAMPLE_HOSPITALS[0],
            bookingUrl: 'https://www.durdans.com/doctors/ruwan-jayawardena',
            consultationNotes: 'Channeling by appointment',
            sourceId: null,
            sourceLabel: 'Durdans Hospital',
            sourceUrl: 'https://www.durdans.com/doctors/ruwan-jayawardena',
            lastObservedAt: '2026-12-04T09:00:00Z',
            isActive: true,
            distanceKm: null,
            scheduleNotice: null,
            schedules: [
              {
                id: 'sched-1',
                doctorHospitalId: 'aff-1',
                dayOfWeek: 1,
                startTime: '16:00:00',
                endTime: '18:30:00',
                feeMinLkr: 3500,
                feeMaxLkr: 4500,
                bookingUrl: 'https://www.durdans.com/doctors/ruwan-jayawardena',
                sourceId: null,
                sourceUrl: 'https://www.durdans.com/doctors/ruwan-jayawardena',
                lastObservedAt: '2026-12-04T09:00:00Z',
                freshness: 'fresh',
                freshnessLabel: null,
                isActive: true,
              },
            ],
          },
        ],
      },
    },
  ],
  total: 1,
  appliedRadiusKm: null,
  usedDistrictFallback: false,
}

describe('DirectoryPage', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('filters doctors by specialty and district against GET /api/catalog/doctors and opens external redirect modal', async () => {
    const requestedDoctorUrls: string[] = []

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString()
      if (url === '/api/catalog/specialties') {
        return new Response(JSON.stringify(SAMPLE_SPECIALTIES), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url.startsWith('/api/catalog/hospitals')) {
        return new Response(JSON.stringify(SAMPLE_HOSPITALS), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      if (url.startsWith('/api/catalog/doctors')) {
        requestedDoctorUrls.push(url)
        return new Response(JSON.stringify(SAMPLE_SEARCH_RESPONSE), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      throw new Error(`Unexpected fetch: ${url}`)
    })

    renderDirectory()

    expect(await screen.findByText('Dr. Ruwan Jayawardena')).toBeTruthy()

    const specialtySelect = screen.getByLabelText(/specialty/i)
    fireEvent.change(specialtySelect, { target: { value: 'cardiology' } })

    const districtSelect = screen.getByLabelText(/district/i)
    fireEvent.change(districtSelect, { target: { value: 'Colombo' } })

    await waitFor(() => {
      expect(
        requestedDoctorUrls.some(
          (u) =>
            u.includes('specialty=cardiology') &&
            u.includes('district=Colombo'),
        ),
      ).toBe(true)
    })

    // Clicking Hospital Channeling Page opens the plain-English redirect modal
    fireEvent.click(
      await screen.findByRole('button', { name: /hospital channeling page/i }),
    )

    const modal = await screen.findByRole('dialog', {
      name: /leaving medibridge ai/i,
    })
    expect(modal.textContent).toMatch(/does not book appointments/i)
  })
})
