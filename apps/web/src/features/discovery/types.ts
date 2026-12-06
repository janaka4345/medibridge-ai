import { z } from 'zod'

const verificationStatusSchema = z.enum([
  'specialist_verified',
  'general_verified',
  'unverified_sourced',
  'verification_expired',
])

export const safetyOutcomeSchema = z.enum([
  'emergency',
  'urgent_same_day',
  'routine',
])
export type SafetyOutcome = z.infer<typeof safetyOutcomeSchema>

export const ageBandSchema = z.enum([
  'infant_under_1',
  'child_1_to_12',
  'adolescent_13_to_17',
  'adult_18_to_64',
  'older_adult_65_plus',
  'unknown',
])
export type AgeBand = z.infer<typeof ageBandSchema>

export const severitySchema = z.enum(['mild', 'moderate', 'severe', 'unknown'])
export type Severity = z.infer<typeof severitySchema>

export const onsetSchema = z.enum(['sudden', 'gradual', 'unknown'])
export type Onset = z.infer<typeof onsetSchema>

export const pregnancySchema = z.enum(['true', 'false', 'unknown'])
export type PregnancyStatus = z.infer<typeof pregnancySchema>

export const discoveryIntakeSchema = z.object({
  age_band: ageBandSchema.default('unknown'),
  severity: severitySchema.default('unknown'),
  onset: onsetSchema.default('unknown'),
  duration_hours: z.number().min(0).nullable().default(null),
  is_pregnant: pregnancySchema.default('unknown'),
  symptoms: z.array(z.string()).default([]),
  district: z.string().nullable().default(null),
  city: z.string().nullable().default(null),
  day_of_week: z.number().int().min(0).max(6).nullable().default(null),
  verified_only: z.boolean().default(false),
})
export type DiscoveryIntake = z.infer<typeof discoveryIntakeSchema>

export const statusPayloadSchema = z.object({
  stage: z.string(),
  label: z.string(),
})
export type StatusPayload = z.infer<typeof statusPayloadSchema>

export const safetyCardPayloadSchema = z.object({
  outcome: safetyOutcomeSchema,
  ruleset_version: z.string().nullable().default(null),
  watermark_unreviewed: z.boolean().default(false),
  unreviewed_notice: z.string().nullable().default(null),
  escalation_copy: z.string().nullable().default(null),
  hotline: z.string().nullable().default(null),
  allow_continue: z.boolean().default(true),
  matched_rule_ids: z.array(z.string()).default([]),
  fail_closed: z.boolean().default(false),
})
export type SafetyCardPayload = z.infer<typeof safetyCardPayloadSchema>

export const intakeCardPayloadSchema = z.object({
  intake: discoveryIntakeSchema,
  editable: z.boolean().default(true),
  clarification_turns_used: z.number().int().default(0),
})
export type IntakeCardPayload = z.infer<typeof intakeCardPayloadSchema>

export const specialtyItemPayloadSchema = z.object({
  specialty_code: z.string(),
  specialty_id: z.string().nullable().default(null),
  display_name: z.string(),
  weight: z.enum(['primary', 'secondary']).default('primary'),
  matched_mapping_ids: z.array(z.string()).default([]),
  boosted_by_demographics: z.boolean().default(false),
  is_fallback: z.boolean().default(false),
})
export type SpecialtyItemPayload = z.infer<typeof specialtyItemPayloadSchema>

export const specialtiesCardPayloadSchema = z.object({
  items: z.array(specialtyItemPayloadSchema),
  fallback_included: z.boolean().default(true),
  uncertainty_note: z.string(),
})
export type SpecialtiesCardPayload = z.infer<
  typeof specialtiesCardPayloadSchema
>

export const shortlistSchedulePayloadSchema = z.object({
  schedule_id: z.string(),
  day_of_week: z.number().int().min(0).max(6),
  start_time: z.string(),
  end_time: z.string().nullable().default(null),
  fee_min_lkr: z.number().int().nullable().default(null),
  fee_max_lkr: z.number().int().nullable().default(null),
  booking_url: z.string().nullable().default(null),
  source_url: z.string().nullable().default(null),
  last_observed_at: z.string(),
  freshness: z.enum(['fresh', 'stale', 'hidden_expired']),
  is_stale: z.boolean(),
})
export type ShortlistSchedulePayload = z.infer<
  typeof shortlistSchedulePayloadSchema
>

export const shortlistAffiliationPayloadSchema = z.object({
  hospital_id: z.string(),
  hospital_name: z.string(),
  branch_name: z.string().nullable().default(null),
  city: z.string().nullable().default(null),
  district: z.string().nullable().default(null),
  distance_km: z.number().nullable().default(null),
  booking_url: z.string().nullable().default(null),
  source_label: z.string().nullable().default(null),
  schedules: z.array(shortlistSchedulePayloadSchema).default([]),
  schedule_notice: z.string().nullable().default(null),
})
export type ShortlistAffiliationPayload = z.infer<
  typeof shortlistAffiliationPayloadSchema
>

export const shortlistDoctorPayloadSchema = z.object({
  doctor_id: z.string(),
  canonical_name: z.string(),
  title: z.string().nullable().default(null),
  qualifications_text: z.string().nullable().default(null),
  verification_status: verificationStatusSchema.catch('unverified_sourced'),
  verification_badge_label: z.string(),
  specialty_codes: z.array(z.string()).default([]),
  nearest_distance_km: z.number().nullable().default(null),
  affiliations: z.array(shortlistAffiliationPayloadSchema).default([]),
})
export type ShortlistDoctorPayload = z.infer<
  typeof shortlistDoctorPayloadSchema
>

export const shortlistCardPayloadSchema = z.object({
  doctors: z.array(shortlistDoctorPayloadSchema).default([]),
  total: z.number().int().default(0),
  applied_radius_km: z.number().nullable().default(null),
  used_district_fallback: z.boolean().default(false),
})
export type ShortlistCardPayload = z.infer<typeof shortlistCardPayloadSchema>

export const degradedCardPayloadSchema = z.object({
  reason: z.string(),
  message: z.string(),
  manual_search_available: z.boolean().default(true),
  suggested_specialty_codes: z.array(z.string()).default([]),
  suggested_district: z.string().nullable().default(null),
})
export type DegradedCardPayload = z.infer<typeof degradedCardPayloadSchema>

export const threadSummarySchema = z.object({
  id: z.string(),
  title: z.string().nullable(),
  createdAt: z.string(),
  updatedAt: z.string(),
  turnCount: z.number().int(),
  lastSafetyOutcome: safetyOutcomeSchema.nullable(),
})
export type ThreadSummary = z.infer<typeof threadSummarySchema>

export const threadListResponseSchema = z.object({
  items: z.array(threadSummarySchema),
})

export const turnRecordSchema = z.object({
  id: z.string(),
  turnIndex: z.number().int(),
  entryMode: z.enum(['message', 'intake_edit']).catch('message'),
  userMessage: z.string(),
  safety: safetyCardPayloadSchema,
  intake: intakeCardPayloadSchema,
  specialties: specialtiesCardPayloadSchema.nullable(),
  shortlist: shortlistCardPayloadSchema.nullable(),
  degraded: degradedCardPayloadSchema.nullable(),
  assistantText: z.string(),
  rulesetVersion: z.string().nullable(),
  guardrailPassed: z.boolean(),
  guardrailRetried: z.boolean(),
  createdAt: z.string(),
})
export type TurnRecord = z.infer<typeof turnRecordSchema>

export const threadDetailResponseSchema = z.object({
  id: z.string(),
  title: z.string().nullable(),
  createdAt: z.string(),
  updatedAt: z.string(),
  turns: z.array(turnRecordSchema),
})
export type ThreadDetailResponse = z.infer<typeof threadDetailResponseSchema>

export const savedDoctorSummarySchema = z.object({
  doctorId: z.string(),
  canonicalName: z.string(),
  title: z.string().nullable(),
  qualificationsText: z.string().nullable(),
  verificationStatus: verificationStatusSchema.catch('unverified_sourced'),
  verificationBadgeLabel: z.string(),
  specialtyCodes: z.array(z.string()),
})

export const savedDoctorItemSchema = z.object({
  id: z.string(),
  doctorId: z.string(),
  note: z.string().nullable(),
  createdAt: z.string(),
  doctor: savedDoctorSummarySchema.nullable(),
})
export type SavedDoctorItem = z.infer<typeof savedDoctorItemSchema>

export const savedDoctorListResponseSchema = z.object({
  items: z.array(savedDoctorItemSchema),
})

export const guestTransferResponseSchema = z.object({
  guestSessionId: z.string(),
  transferredThreadCount: z.number().int(),
  transferredThreadIds: z.array(z.string()),
})
export type GuestTransferResponse = z.infer<typeof guestTransferResponseSchema>

export interface IntakeEditPatch {
  ageBand?: AgeBand
  severity?: Severity
  onset?: Onset
  durationHours?: number | null
  isPregnant?: PregnancyStatus
  symptoms?: Array<string>
  district?: string | null
  city?: string | null
  dayOfWeek?: number | null
  verifiedOnly?: boolean
}

export interface ChatMessage {
  id: string
  role: 'patient' | 'assistant'
  text: string
  entryMode?: 'message' | 'intake_edit'
  createdAt: string
}

export const EMPTY_INTAKE: DiscoveryIntake = {
  age_band: 'unknown',
  severity: 'unknown',
  onset: 'unknown',
  duration_hours: null,
  is_pregnant: 'unknown',
  symptoms: [],
  district: null,
  city: null,
  day_of_week: null,
  verified_only: false,
}

export function formatSymptomLabel(raw: string): string {
  const spaced = raw.replace(/[_-]+/g, ' ').trim()
  if (!spaced) {
    return raw
  }
  return spaced.charAt(0).toUpperCase() + spaced.slice(1)
}

export function formatDurationHours(hours: number | null): string {
  if (hours === null || Number.isNaN(hours)) {
    return ''
  }
  if (hours < 24) {
    return `${Math.round(hours)} ${Math.round(hours) === 1 ? 'hour' : 'hours'}`
  }
  const days = Math.round((hours / 24) * 10) / 10
  if (days < 14) {
    return `${days} ${days === 1 ? 'day' : 'days'}`
  }
  const weeks = Math.round((days / 7) * 10) / 10
  return `${weeks} ${weeks === 1 ? 'week' : 'weeks'}`
}

export function parseDurationInputToHours(input: string): number | null {
  const cleaned = input.trim().toLowerCase()
  if (!cleaned) {
    return null
  }
  const match = cleaned.match(
    /^(\d+(?:\.\d+)?)\s*(h|hr|hrs|hour|hours|d|day|days|w|wk|wks|week|weeks|m|mo|month|months)?$/,
  )
  if (!match) {
    return null
  }
  const value = Number.parseFloat(match[1])
  if (Number.isNaN(value) || value < 0) {
    return null
  }
  const unit = match.at(2) || 'days'
  if (unit.startsWith('h')) {
    return value
  }
  if (unit.startsWith('w')) {
    return value * 24 * 7
  }
  if (unit.startsWith('m')) {
    return value * 24 * 30
  }
  return value * 24
}

export const DISCOVERY_THREADS_QUERY_KEY = ['discovery', 'threads'] as const
export const DISCOVERY_SAVED_DOCTORS_QUERY_KEY = [
  'discovery',
  'saved-doctors',
] as const

/** Generate an RFC 9562 UUIDv7 for time-ordered discovery thread IDs (ADR-0005). */
export function generateUuidV7(): string {
  const bytes = new Uint8Array(16)
  if (
    typeof crypto !== 'undefined' &&
    typeof crypto.getRandomValues === 'function'
  ) {
    crypto.getRandomValues(bytes)
  } else {
    for (let i = 0; i < 16; i += 1) {
      bytes[i] = Math.floor(Math.random() * 256)
    }
  }

  const nowMs = BigInt(Date.now())
  bytes[0] = Number((nowMs >> 40n) & 0xffn)
  bytes[1] = Number((nowMs >> 32n) & 0xffn)
  bytes[2] = Number((nowMs >> 24n) & 0xffn)
  bytes[3] = Number((nowMs >> 16n) & 0xffn)
  bytes[4] = Number((nowMs >> 8n) & 0xffn)
  bytes[5] = Number(nowMs & 0xffn)

  // Version 7 (0111) and RFC 4122/9562 variant (10xx)
  bytes[6] = (bytes[6] & 0x0f) | 0x70
  bytes[8] = (bytes[8] & 0x3f) | 0x80

  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}
