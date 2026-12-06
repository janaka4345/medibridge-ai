import type {
  CatalogEntityType,
  CatalogRevision,
  DoctorAffiliation,
  DoctorProfile,
  Hospital,
  PublicationStatus,
  PublishedSchedule,
  SlmcRegisterType,
  SpecialtyAlias,
  VerificationMethod,
  VerificationStatus,
} from '@/features/directory/types'
import { apiJson } from '@/lib/api-client'

export interface DoctorSpecialtyAssignmentPayload {
  code: string
  isPrimary: boolean
}

export interface CreateDoctorPayload {
  canonicalName: string
  title?: string | null
  qualificationsText?: string | null
  slmcNumber?: string | null
  slmcRegisterType?: SlmcRegisterType | null
  verificationStatus?: VerificationStatus
  publicationStatus?: PublicationStatus
  specialties: DoctorSpecialtyAssignmentPayload[]
  reason: string
}

export interface UpdateDoctorPayload {
  canonicalName?: string
  title?: string | null
  qualificationsText?: string | null
  slmcNumber?: string | null
  slmcRegisterType?: SlmcRegisterType | null
  publicationStatus?: PublicationStatus
  specialties?: DoctorSpecialtyAssignmentPayload[]
  reason: string
}

export interface VerifyDoctorPayload {
  slmcNumber: string
  slmcRegisterType: SlmcRegisterType
  verificationMethod: VerificationMethod
  verificationExpiresAt?: string | null
  reason: string
}

export interface SuppressDoctorPayload {
  reason: string
}

export interface UpsertAffiliationPayload {
  hospitalId: string
  bookingUrl?: string | null
  consultationNotes?: string | null
  sourceLabel?: string | null
  sourceUrl?: string | null
  isActive?: boolean
  reason: string
}

export interface CreateSchedulePayload {
  dayOfWeek: number
  startTime: string
  endTime?: string | null
  feeMinLkr?: number | null
  feeMaxLkr?: number | null
  bookingUrl?: string | null
  reason: string
}

export interface UpdateSchedulePayload {
  dayOfWeek?: number
  startTime?: string
  endTime?: string | null
  feeMinLkr?: number | null
  feeMaxLkr?: number | null
  bookingUrl?: string | null
  isActive?: boolean
  reason: string
}

export interface CreateHospitalPayload {
  nameI18n: Record<string, string | null>
  branchName?: string | null
  address?: string | null
  city?: string | null
  district?: string | null
  province?: string | null
  latitude?: number | null
  longitude?: number | null
  phone?: string | null
  websiteUrl?: string | null
  defaultBookingUrl?: string | null
  reason: string
}

export interface UpdateHospitalPayload {
  nameI18n?: Record<string, string | null>
  branchName?: string | null
  address?: string | null
  city?: string | null
  district?: string | null
  province?: string | null
  latitude?: number | null
  longitude?: number | null
  phone?: string | null
  websiteUrl?: string | null
  defaultBookingUrl?: string | null
  isActive?: boolean
  reason: string
}

export interface CreateSpecialtyAliasPayload {
  specialtyCode: string
  alias: string
  sourceHint?: string | null
  reason: string
}

function jsonRequestInit(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
}

export async function fetchAdminDoctors(params?: {
  q?: string
  publicationStatus?: PublicationStatus
}): Promise<DoctorProfile[]> {
  const search = new URLSearchParams()
  if (params?.q?.trim()) {
    search.set('q', params.q.trim())
  }
  if (params?.publicationStatus) {
    search.set('publicationStatus', params.publicationStatus)
  }
  const qs = search.toString()
  return apiJson<DoctorProfile[]>(
    qs ? `/api/catalog/admin/doctors?${qs}` : '/api/catalog/admin/doctors',
  )
}

export async function fetchAdminHospitals(): Promise<Hospital[]> {
  return apiJson<Hospital[]>('/api/catalog/admin/hospitals')
}

export async function fetchAdminSpecialtyAliases(
  specialtyCode?: string,
): Promise<SpecialtyAlias[]> {
  const qs = specialtyCode
    ? `?specialtyCode=${encodeURIComponent(specialtyCode)}`
    : ''
  return apiJson<SpecialtyAlias[]>(`/api/catalog/admin/specialty-aliases${qs}`)
}

export async function fetchAdminRevisions(params?: {
  entityType?: CatalogEntityType
  entityId?: string
  limit?: number
}): Promise<CatalogRevision[]> {
  const search = new URLSearchParams()
  if (params?.entityType) {
    search.set('entityType', params.entityType)
  }
  if (params?.entityId) {
    search.set('entityId', params.entityId)
  }
  if (params?.limit) {
    search.set('limit', String(params.limit))
  }
  const qs = search.toString()
  return apiJson<CatalogRevision[]>(
    qs ? `/api/catalog/admin/revisions?${qs}` : '/api/catalog/admin/revisions',
  )
}

export async function createDoctor(
  payload: CreateDoctorPayload,
): Promise<DoctorProfile> {
  return apiJson<DoctorProfile>(
    '/api/catalog/admin/doctors',
    jsonRequestInit('POST', payload),
  )
}

export async function updateDoctor(
  doctorId: string,
  payload: UpdateDoctorPayload,
): Promise<DoctorProfile> {
  return apiJson<DoctorProfile>(
    `/api/catalog/admin/doctors/${doctorId}`,
    jsonRequestInit('PATCH', payload),
  )
}

export async function verifyDoctor(
  doctorId: string,
  payload: VerifyDoctorPayload,
): Promise<DoctorProfile> {
  return apiJson<DoctorProfile>(
    `/api/catalog/admin/doctors/${doctorId}/verify`,
    jsonRequestInit('POST', payload),
  )
}

export async function suppressDoctorOptOut(
  doctorId: string,
  payload: SuppressDoctorPayload,
): Promise<DoctorProfile> {
  return apiJson<DoctorProfile>(
    `/api/catalog/admin/doctors/${doctorId}/suppress-opt-out`,
    jsonRequestInit('POST', payload),
  )
}

export async function upsertAffiliation(
  doctorId: string,
  payload: UpsertAffiliationPayload,
): Promise<DoctorAffiliation> {
  return apiJson<DoctorAffiliation>(
    `/api/catalog/admin/doctors/${doctorId}/affiliations`,
    jsonRequestInit('POST', payload),
  )
}

export async function createSchedule(
  affiliationId: string,
  payload: CreateSchedulePayload,
): Promise<PublishedSchedule> {
  return apiJson<PublishedSchedule>(
    `/api/catalog/admin/affiliations/${affiliationId}/schedules`,
    jsonRequestInit('POST', payload),
  )
}

export async function updateSchedule(
  scheduleId: string,
  payload: UpdateSchedulePayload,
): Promise<PublishedSchedule> {
  return apiJson<PublishedSchedule>(
    `/api/catalog/admin/schedules/${scheduleId}`,
    jsonRequestInit('PATCH', payload),
  )
}

export async function createHospital(
  payload: CreateHospitalPayload,
): Promise<Hospital> {
  return apiJson<Hospital>(
    '/api/catalog/admin/hospitals',
    jsonRequestInit('POST', payload),
  )
}

export async function updateHospital(
  hospitalId: string,
  payload: UpdateHospitalPayload,
): Promise<Hospital> {
  return apiJson<Hospital>(
    `/api/catalog/admin/hospitals/${hospitalId}`,
    jsonRequestInit('PATCH', payload),
  )
}

export async function createSpecialtyAlias(
  payload: CreateSpecialtyAliasPayload,
): Promise<SpecialtyAlias> {
  return apiJson<SpecialtyAlias>(
    '/api/catalog/admin/specialty-aliases',
    jsonRequestInit('POST', payload),
  )
}
