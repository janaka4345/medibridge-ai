/**
 * THROWAWAY PROTOTYPE DATA — in-memory only, no backend calls.
 * Reflects MediBridge AI v1 locked domain terms (GLOSSARY.md) & ADR-0002..0005.
 */

export type DiscoveryScenario =
  | 'consent'
  | 'intake'
  | 'shortlist'
  | 'emergency'
  | 'degraded'

export interface StructuredIntakeState {
  symptoms: string[]
  duration: string
  ageBand: 'child' | 'adult' | 'older_adult'
  district: string
  urgencySignal: 'routine' | 'urgent_same_day' | 'emergency'
  hospitalPreference: string
}

export interface SpecialtySuggestion {
  id: string
  name: string
  confidence: 'primary' | 'alternative' | 'fallback'
  rationale: string
}

export interface PublishedScheduleEntry {
  hospitalName: string
  district: string
  days: string
  timeWindow: string
  feeLkr?: string
  observedDaysAgo: number
  isStale: boolean
  sourceName: string
  bookingUrl: string
}

export interface DoctorShortlistItem {
  id: string
  fullName: string
  qualifications: string
  specialtyId: string
  specialtyName: string
  verificationStatus: 'verified_specialist' | 'verified_general' | 'unverified_sourced'
  slmcNumber?: string
  verifiedAt?: string
  distanceKm?: number
  schedules: PublishedScheduleEntry[]
}

export const CONSENT_VERSION = 'v1.0-lk-2026'

export const INITIAL_INTAKE: StructuredIntakeState = {
  symptoms: ['Persistent dry cough', 'Mild wheezing at night'],
  duration: '10 days',
  ageBand: 'adult',
  district: 'Colombo',
  urgencySignal: 'routine',
  hospitalPreference: 'Any private hospital in Colombo',
}

export const EMERGENCY_TRIGGER_TERMS = [
  'chest pain',
  'shortness of breath',
  'cannot breathe',
  'difficulty breathing',
  'fainted',
  'unconscious',
  'stroke',
  'severe bleeding',
  'suicidal',
]

export const MOCK_SPECIALTIES: SpecialtySuggestion[] = [
  {
    id: 'respiratory_medicine',
    name: 'Respiratory Medicine (Chest Physician)',
    confidence: 'primary',
    rationale:
      'Matches persistent cough lasting over a week with nocturnal wheezing.',
  },
  {
    id: 'ent',
    name: 'ENT (Ear, Nose & Throat)',
    confidence: 'alternative',
    rationale:
      'Relevant if the cough is linked to post-nasal drip or throat irritation.',
  },
  {
    id: 'general_medicine',
    name: 'General Physician (Fallback)',
    confidence: 'fallback',
    rationale:
      'Always a safe first stop when symptoms overlap multiple areas or feel uncertain.',
  },
]

export const MOCK_DOCTORS: DoctorShortlistItem[] = [
  {
    id: 'doc-1',
    fullName: 'Dr. Anura Jayasinghe',
    qualifications: 'MBBS (Col), MD (Medicine), FCCP',
    specialtyId: 'respiratory_medicine',
    specialtyName: 'Respiratory Medicine',
    verificationStatus: 'verified_specialist',
    slmcNumber: 'SLMC-18422',
    verifiedAt: '2026-11-18',
    distanceKm: 3.4,
    schedules: [
      {
        hospitalName: 'Durdans Hospital — Colombo 03',
        district: 'Colombo',
        days: 'Mon, Wed, Fri',
        timeWindow: '16:30 – 18:30',
        feeLkr: 'LKR 3,500',
        observedDaysAgo: 2,
        isStale: false,
        sourceName: 'Durdans Hospital Directory',
        bookingUrl: 'https://www.durdans.com/channeling',
      },
      {
        hospitalName: 'Asiri Central Hospital — Colombo 10',
        district: 'Colombo',
        days: 'Sat',
        timeWindow: '09:00 – 11:00',
        feeLkr: 'LKR 3,800',
        observedDaysAgo: 5,
        isStale: false,
        sourceName: 'Asiri Health Directory',
        bookingUrl: 'https://www.asirihealth.com',
      },
    ],
  },
  {
    id: 'doc-2',
    fullName: 'Dr. Nadeesha Fernando',
    qualifications: 'MBBS (Pera), MD (General Medicine)',
    specialtyId: 'general_medicine',
    specialtyName: 'General Medicine',
    verificationStatus: 'verified_general',
    slmcNumber: 'SLMC-24910',
    verifiedAt: '2026-11-04',
    distanceKm: 4.8,
    schedules: [
      {
        hospitalName: 'Ninewells Hospital — Colombo 05',
        district: 'Colombo',
        days: 'Tue, Thu',
        timeWindow: '17:00 – 19:00',
        feeLkr: 'LKR 2,800',
        observedDaysAgo: 38,
        isStale: true,
        sourceName: 'Ninewells Visiting Consultants',
        bookingUrl: 'https://www.ninewellshospital.lk',
      },
    ],
  },
  {
    id: 'doc-3',
    fullName: 'Dr. Kamal Wickramasinghe',
    qualifications: 'MBBS, DLO (ENT)',
    specialtyId: 'ent',
    specialtyName: 'ENT',
    verificationStatus: 'unverified_sourced',
    distanceKm: 5.1,
    schedules: [
      {
        hospitalName: 'Durdans Hospital — Colombo 03',
        district: 'Colombo',
        days: 'Thu, Sun',
        timeWindow: '15:00 – 17:00',
        observedDaysAgo: 6,
        isStale: false,
        sourceName: 'Durdans Hospital Directory',
        bookingUrl: 'https://www.durdans.com/channeling',
      },
    ],
  },
]

export interface DataSourceItem {
  id: string
  name: string
  domain: string
  legalClearance: 'approved' | 'pending_legal_review' | 'suspended'
  lastCrawlAt: string
  lastStatus: 'completed' | 'running' | 'queued' | 'idle'
  itemsStaged: number
  crawlDelaySec: number
}

export interface StagedFieldDiff {
  field: string
  currentValue: string | null
  incomingValue: string | null
  changed: boolean
}

export interface DuplicateCandidate {
  existingDoctorId: string
  fullName: string
  slmcNumber: string
  hospital: string
  similarityScore: number
  matchReason: string
}

export interface StagedChangeItem {
  id: string
  changeType: 'schedule_update' | 'potential_duplicate' | 'new_unverified_profile'
  status: 'pending' | 'approved' | 'rejected' | 'merged'
  doctorName: string
  specialty: string
  sourceName: string
  sourceUrl: string
  observedAt: string
  slmcNumber?: string
  summary: string
  diffs: StagedFieldDiff[]
  duplicateCandidate?: DuplicateCandidate
  decisionNote?: string
}

export const INITIAL_DATA_SOURCES: DataSourceItem[] = [
  {
    id: 'src-durdans',
    name: 'Durdans Hospital Directory',
    domain: 'durdans.com',
    legalClearance: 'approved',
    lastCrawlAt: 'Today, 06:15 IST',
    lastStatus: 'completed',
    itemsStaged: 14,
    crawlDelaySec: 3,
  },
  {
    id: 'src-ninewells',
    name: 'Ninewells Visiting Consultants',
    domain: 'ninewellshospital.lk',
    legalClearance: 'approved',
    lastCrawlAt: 'Yesterday, 22:00 IST',
    lastStatus: 'completed',
    itemsStaged: 9,
    crawlDelaySec: 3,
  },
  {
    id: 'src-asiri',
    name: 'Asiri Health Branch Metadata',
    domain: 'asirihealth.com',
    legalClearance: 'approved',
    lastCrawlAt: '2 days ago',
    lastStatus: 'idle',
    itemsStaged: 6,
    crawlDelaySec: 4,
  },
  {
    id: 'src-nawaloka',
    name: 'Nawaloka Hospital Directory',
    domain: 'nawaloka.com',
    legalClearance: 'pending_legal_review',
    lastCrawlAt: 'Never',
    lastStatus: 'idle',
    itemsStaged: 0,
    crawlDelaySec: 3,
  },
]

export const INITIAL_STAGED_CHANGES: StagedChangeItem[] = [
  {
    id: 'SC-1042',
    changeType: 'schedule_update',
    status: 'pending',
    doctorName: 'Dr. Anura Jayasinghe',
    specialty: 'Respiratory Medicine',
    sourceName: 'Durdans Hospital Directory',
    sourceUrl: 'https://www.durdans.com/doctors/anura-jayasinghe',
    observedAt: '2026-12-02 06:18 IST',
    slmcNumber: 'SLMC-18422',
    summary: 'Wednesday channeling time shifted 16:30 → 17:00; Saturday morning session added.',
    diffs: [
      {
        field: 'SLMC Registration',
        currentValue: 'SLMC-18422 (Verified Specialist)',
        incomingValue: 'SLMC-18422',
        changed: false,
      },
      {
        field: 'Hospital Affiliation',
        currentValue: 'Durdans Hospital — Colombo 03',
        incomingValue: 'Durdans Hospital — Colombo 03',
        changed: false,
      },
      {
        field: 'Wednesday Session',
        currentValue: '16:30 – 18:30',
        incomingValue: '17:00 – 19:00',
        changed: true,
      },
      {
        field: 'Saturday Session',
        currentValue: null,
        incomingValue: '09:00 – 11:00',
        changed: true,
      },
      {
        field: 'Published Fee',
        currentValue: 'LKR 3,500',
        incomingValue: 'LKR 3,500',
        changed: false,
      },
    ],
  },
  {
    id: 'SC-1043',
    changeType: 'potential_duplicate',
    status: 'pending',
    doctorName: 'Dr. Dilani Perera',
    specialty: 'Dermatology',
    sourceName: 'Ninewells Visiting Consultants',
    sourceUrl: 'https://www.ninewellshospital.lk/consultants/dilani-perera',
    observedAt: '2026-12-01 22:04 IST',
    summary: 'Matches existing verified doctor Dr. D. M. Perera (89% name similarity).',
    diffs: [
      {
        field: 'Doctor Name',
        currentValue: 'Dr. D. M. Perera',
        incomingValue: 'Dr. Dilani Perera',
        changed: true,
      },
      {
        field: 'SLMC Registration',
        currentValue: 'SLMC-22109 (Verified Specialist)',
        incomingValue: 'Not listed on hospital website',
        changed: true,
      },
      {
        field: 'Primary Specialty',
        currentValue: 'Dermatology',
        incomingValue: 'Dermatology',
        changed: false,
      },
      {
        field: 'Hospital',
        currentValue: 'Durdans Hospital — Colombo 03',
        incomingValue: 'Ninewells Hospital — Colombo 05 (Additional hospital)',
        changed: true,
      },
      {
        field: 'Clinic Schedule',
        currentValue: 'Mon, Thu 16:00 – 18:00 (Durdans)',
        incomingValue: 'Tue 17:30 – 19:30 (Ninewells)',
        changed: true,
      },
    ],
    duplicateCandidate: {
      existingDoctorId: 'doc-22109',
      fullName: 'Dr. D. M. Perera',
      slmcNumber: 'SLMC-22109',
      hospital: 'Durdans Hospital — Colombo 03',
      similarityScore: 0.89,
      matchReason: 'Similar name, same specialty (Dermatology), and same district (Colombo)',
    },
  },
  {
    id: 'SC-1044',
    changeType: 'new_unverified_profile',
    status: 'pending',
    doctorName: 'Dr. Kamal Wickramasinghe',
    specialty: 'ENT',
    sourceName: 'Durdans Hospital Directory',
    sourceUrl: 'https://www.durdans.com/doctors/kamal-wickramasinghe',
    observedAt: '2026-12-02 06:21 IST',
    summary: 'New doctor listed without an SLMC number — will appear as Unverified until checked.',
    diffs: [
      {
        field: 'Doctor Name',
        currentValue: null,
        incomingValue: 'Dr. Kamal Wickramasinghe',
        changed: true,
      },
      {
        field: 'Qualifications',
        currentValue: null,
        incomingValue: 'MBBS, DLO (ENT)',
        changed: true,
      },
      {
        field: 'SLMC Registration',
        currentValue: null,
        incomingValue: 'Not listed — will publish as Unverified',
        changed: true,
      },
      {
        field: 'Hospital & Schedule',
        currentValue: null,
        incomingValue: 'Durdans Hospital — Thu, Sun 15:00 – 17:00',
        changed: true,
      },
    ],
  },
]
