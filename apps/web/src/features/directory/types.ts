export type SlmcRegisterType = 'general' | 'specialist'

export type VerificationStatus =
  | 'specialist_verified'
  | 'general_verified'
  | 'unverified_sourced'
  | 'verification_expired'

export type VerificationMethod =
  'manual_slmc_lookup' | 'hospital_attestation' | 'slmc_data_feed'

export type PublicationStatus = 'active' | 'hidden' | 'suppressed_opt_out'

export type ScheduleFreshness = 'fresh' | 'stale' | 'hidden_expired'

export type CatalogEntityType =
  | 'specialty'
  | 'specialty_alias'
  | 'hospital'
  | 'doctor'
  | 'doctor_hospital'
  | 'published_schedule'

export type CatalogRevisionAction =
  'create' | 'update' | 'verify' | 'merge' | 'suppress_opt_out' | 'deactivate'

export interface Specialty {
  id: string
  code: string
  nameI18n: Record<string, string | null>
  isActive: boolean
}

export interface SpecialtyAlias {
  id: string
  specialtyId: string
  specialtyCode: string
  alias: string
  normalizedAlias: string
  sourceHint: string | null
}

export interface Hospital {
  id: string
  nameI18n: Record<string, string | null>
  branchName: string | null
  address: string | null
  city: string | null
  district: string | null
  province: string | null
  latitude: number | null
  longitude: number | null
  phone: string | null
  websiteUrl: string | null
  defaultBookingUrl: string | null
  isActive: boolean
}

export interface PublishedSchedule {
  id: string
  doctorHospitalId: string
  dayOfWeek: number
  startTime: string
  endTime: string | null
  feeMinLkr: number | null
  feeMaxLkr: number | null
  bookingUrl: string | null
  sourceId: string | null
  sourceUrl: string | null
  lastObservedAt: string
  freshness: ScheduleFreshness
  freshnessLabel: string | null
  isActive: boolean
}

export interface DoctorAffiliation {
  id: string
  doctorId: string
  hospital: Hospital
  bookingUrl: string | null
  consultationNotes: string | null
  sourceId: string | null
  sourceLabel: string | null
  sourceUrl: string | null
  lastObservedAt: string
  isActive: boolean
  schedules: PublishedSchedule[]
  distanceKm: number | null
  scheduleNotice: string | null
}

export interface DoctorSpecialtyLink {
  specialty: Specialty
  isPrimary: boolean
}

export interface DoctorProfile {
  id: string
  canonicalName: string
  normalizedName: string
  title: string | null
  qualificationsText: string | null
  photoUrl: string | null
  slmcNumber: string | null
  slmcRegisterType: SlmcRegisterType | null
  verificationStatus: VerificationStatus
  effectiveVerificationStatus: VerificationStatus
  verificationBadgeLabel: string
  verifiedAt: string | null
  verifiedByUserId: string | null
  verificationMethod: VerificationMethod | null
  verificationExpiresAt: string | null
  publicationStatus: PublicationStatus
  mergedIntoDoctorId: string | null
  specialties: DoctorSpecialtyLink[]
  affiliations: DoctorAffiliation[]
}

export interface DoctorSearchHit {
  doctor: DoctorProfile
  nearestDistanceKm: number | null
  matchedPrimarySpecialty: boolean
  bestScheduleFreshness: ScheduleFreshness | null
}

export interface DoctorSearchResponse {
  items: DoctorSearchHit[]
  total: number
  appliedRadiusKm: number | null
  usedDistrictFallback: boolean
}

export interface CatalogRevision {
  id: string
  entityType: CatalogEntityType
  entityId: string
  action: CatalogRevisionAction
  beforeSnapshot: Record<string, unknown> | null
  afterSnapshot: Record<string, unknown> | null
  actorUserId: string | null
  reason: string
  createdAt: string
}

export interface DoctorSearchParams {
  specialty?: string
  q?: string
  district?: string
  city?: string
  hospitalId?: string
  lat?: number
  lng?: number
  radiusKm?: number
  verifiedOnly?: boolean
  limit?: number
  offset?: number
}

export interface ExternalRedirectTarget {
  doctorName: string
  hospitalName: string
  destinationUrl: string
}
