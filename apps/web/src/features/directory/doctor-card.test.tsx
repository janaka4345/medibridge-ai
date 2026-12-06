import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { DoctorCard } from './doctor-card'
import type { DoctorSearchHit } from './types'

function makeDoctorHit(
  overrides: Partial<DoctorSearchHit['doctor']> & {
    nearestDistanceKm?: number | null
  } = {},
): DoctorSearchHit {
  const { nearestDistanceKm = null, ...doctorOverrides } = overrides
  return {
    nearestDistanceKm,
    matchedPrimarySpecialty: true,
    bestScheduleFreshness: 'fresh',
    doctor: {
      id: '11111111-1111-1111-1111-111111111111',
      canonicalName: 'Dr. Ruwan Jayawardena',
      normalizedName: 'ruwan jayawardena',
      title: 'Consultant Cardiologist',
      qualificationsText: 'MBBS (Colombo), MD (Medicine), MRCP (UK)',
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
          specialty: {
            id: 'spec-1',
            code: 'cardiology',
            nameI18n: { en: 'Cardiology' },
            isActive: true,
          },
          isPrimary: true,
        },
      ],
      affiliations: [
        {
          id: 'aff-1',
          doctorId: '11111111-1111-1111-1111-111111111111',
          hospital: {
            id: 'hosp-1',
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
          bookingUrl: 'https://www.durdans.com/doctors/ruwan-jayawardena',
          consultationNotes: 'Channeling by appointment',
          sourceId: null,
          sourceLabel: 'Durdans Hospital',
          sourceUrl: 'https://www.durdans.com/doctors/ruwan-jayawardena',
          lastObservedAt: '2026-12-04T09:00:00Z',
          isActive: true,
          distanceKm: 2.4,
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
      ...doctorOverrides,
    },
  }
}

describe('DoctorCard', () => {
  afterEach(() => {
    cleanup()
  })

  it('distinguishes Verified Specialist, Verified General, and Unverified Sourced badge hierarchy', () => {
    const specialistHit = makeDoctorHit()
    const generalHit = makeDoctorHit({
      id: '22222222-2222-2222-2222-222222222222',
      canonicalName: 'Dr. Nimali Perera',
      slmcNumber: 'SLMC-GEN-2001',
      slmcRegisterType: 'general',
      verificationStatus: 'general_verified',
      effectiveVerificationStatus: 'general_verified',
      verificationBadgeLabel: 'Verified Doctor (SLMC)',
    })
    const unverifiedHit = makeDoctorHit({
      id: '33333333-3333-3333-3333-333333333333',
      canonicalName: 'Dr. Kasun Bandara',
      slmcNumber: null,
      slmcRegisterType: null,
      verificationStatus: 'unverified_sourced',
      effectiveVerificationStatus: 'unverified_sourced',
      verificationBadgeLabel: 'Unverified — sourced from Ninewells Hospital',
    })

    const onSelectDoctor = vi.fn()
    const onRequestRedirect = vi.fn()
    const now = new Date('2026-12-06T09:00:00Z')

    render(
      <>
        <DoctorCard
          hit={specialistHit}
          now={now}
          onSelectDoctor={onSelectDoctor}
          onRequestRedirect={onRequestRedirect}
        />
        <DoctorCard
          hit={generalHit}
          now={now}
          onSelectDoctor={onSelectDoctor}
          onRequestRedirect={onRequestRedirect}
        />
        <DoctorCard
          hit={unverifiedHit}
          now={now}
          onSelectDoctor={onSelectDoctor}
          onRequestRedirect={onRequestRedirect}
        />
      </>,
    )

    const badges = screen.getAllByTestId('verification-badge')
    expect(badges).toHaveLength(3)

    expect(badges[0].getAttribute('data-verification-tier')).toBe(
      'specialist_verified',
    )
    expect(badges[0].textContent).toContain('Verified Specialist (SLMC)')

    expect(badges[1].getAttribute('data-verification-tier')).toBe(
      'general_verified',
    )
    expect(badges[1].textContent).toContain('Verified Doctor (SLMC)')

    expect(badges[2].getAttribute('data-verification-tier')).toBe(
      'unverified_sourced',
    )
    expect(badges[2].textContent).toContain(
      'Unverified — sourced from Ninewells Hospital',
    )
  })

  it('displays freshness age and stale warning badge for schedules older than 30 days', () => {
    const staleHit = makeDoctorHit({
      canonicalName: 'Dr. Kasun Bandara',
      affiliations: [
        {
          ...makeDoctorHit().doctor.affiliations[0],
          schedules: [
            {
              ...makeDoctorHit().doctor.affiliations[0].schedules[0],
              lastObservedAt: '2026-10-22T09:00:00Z',
              freshness: 'stale',
              freshnessLabel: 'May be outdated',
            },
          ],
        },
      ],
    })

    render(
      <DoctorCard
        hit={staleHit}
        now={new Date('2026-12-06T09:00:00Z')}
        onSelectDoctor={vi.fn()}
        onRequestRedirect={vi.fn()}
      />,
    )

    expect(screen.getByText(/updated 45 days ago/i)).toBeTruthy()
    expect(screen.getByText(/may be outdated/i)).toBeTruthy()
  })

  it('shows fallback schedule notice when expired schedules are hidden and triggers redirect callback instead of direct navigation', () => {
    const onRequestRedirect = vi.fn()
    const onSelectDoctor = vi.fn()
    const noScheduleHit = makeDoctorHit({
      nearestDistanceKm: 2.4,
      affiliations: [
        {
          ...makeDoctorHit().doctor.affiliations[0],
          schedules: [],
          scheduleNotice: 'Check hospital for current schedule',
        },
      ],
    })

    render(
      <DoctorCard
        hit={noScheduleHit}
        now={new Date('2026-12-06T09:00:00Z')}
        onSelectDoctor={onSelectDoctor}
        onRequestRedirect={onRequestRedirect}
      />,
    )

    expect(
      screen.getByText(/check hospital for current schedule/i),
    ).toBeTruthy()
    expect(screen.getByText(/2\.4 km away/i)).toBeTruthy()

    const redirectButton = screen.getByRole('button', {
      name: /hospital channeling page/i,
    })
    fireEvent.click(redirectButton)

    expect(onRequestRedirect).toHaveBeenCalledWith({
      doctorName: 'Dr. Ruwan Jayawardena',
      hospitalName: 'Durdans Hospital (Colombo 03)',
      destinationUrl: 'https://www.durdans.com/doctors/ruwan-jayawardena',
    })

    fireEvent.click(screen.getByRole('button', { name: /view profile/i }))
    expect(onSelectDoctor).toHaveBeenCalledWith(noScheduleHit.doctor)
  })
})
