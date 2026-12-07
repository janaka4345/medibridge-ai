import type {
  CrawlRunStatus,
  LegalClearanceStatus,
  StagedChange,
  StagedChangeReviewStatus,
  StagedChangeType,
} from './types'
import { getSpecialtyName } from '@/features/directory/formatters'
import type { Specialty } from '@/features/directory/types'

export interface ComparisonRow {
  key: string
  label: string
  currentValue: string | null
  incomingValue: string
  changed: boolean
}

export const ACTIVE_CRAWL_STATUSES = new Set<CrawlRunStatus>([
  'queued',
  'running',
  'ingested',
  'reconciling',
])

export function formatChangeTypeLabel(changeType: StagedChangeType): string {
  switch (changeType) {
    case 'new':
      return 'New listing'
    case 'update':
      return 'Profile update'
    case 'duplicate_candidate':
      return 'Possible duplicate'
  }
}

export function formatReviewStatusLabel(
  status: StagedChangeReviewStatus,
): string {
  switch (status) {
    case 'pending':
      return 'Needs review'
    case 'approved':
      return 'Published'
    case 'merged':
      return 'Combined'
    case 'rejected':
      return 'Declined'
  }
}

export function formatClearanceLabel(status: LegalClearanceStatus): string {
  switch (status) {
    case 'approved':
      return 'Approved'
    case 'pending_review':
      return 'Permission pending'
    case 'revoked':
      return 'Paused'
  }
}

export function formatCrawlRunStatusLabel(status: CrawlRunStatus): string {
  switch (status) {
    case 'queued':
      return 'Scheduled'
    case 'running':
      return 'Checking website'
    case 'ingested':
      return 'Preparing updates'
    case 'reconciling':
      return 'Comparing directory'
    case 'completed':
      return 'Completed'
    case 'failed':
      return 'Check failed'
    case 'drift_aborted':
      return 'Website layout changed'
  }
}

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return 'Not yet checked'
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return 'Not yet checked'
  }
  return new Intl.DateTimeFormat('en-LK', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(date)
}

export function getSafeExternalUrl(value: unknown): string | null {
  if (typeof value !== 'string') {
    return null
  }
  const trimmed = value.trim()
  if (!trimmed) {
    return null
  }
  try {
    const parsed = new URL(trimmed)
    if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
      return parsed.toString()
    }
  } catch {
    return null
  }
  return null
}

function readString(
  payload: Record<string, unknown>,
  key: string,
): string | null {
  const val = payload[key]
  if (typeof val !== 'string') {
    return null
  }
  const trimmed = val.trim()
  return trimmed ? trimmed : null
}

function formatDiffValue(
  value: unknown,
  specialtyByCode: Map<string, Specialty>,
  isSpecialtyList = false,
): string | null {
  if (value === null || value === undefined) {
    return null
  }
  if (Array.isArray(value)) {
    const parts = value
      .map((item) => {
        if (typeof item === 'string') {
          if (isSpecialtyList) {
            const spec = specialtyByCode.get(item.trim().toLowerCase())
            return spec ? getSpecialtyName(spec) : item
          }
          return item.trim()
        }
        return formatScheduleItem(item)
      })
      .filter((s): s is string => Boolean(s))
    return parts.length > 0 ? parts.join(', ') : null
  }
  if (typeof value === 'string') {
    const trimmed = value.trim()
    return trimmed ? trimmed : null
  }
  if (typeof value === 'number' || typeof value === 'boolean') {
    return String(value)
  }
  return formatScheduleItem(value)
}

function formatScheduleItem(item: unknown): string | null {
  if (!item || typeof item !== 'object') {
    return null
  }
  const record = item as Record<string, unknown>
  const parts: string[] = []
  if (typeof record.hospital === 'string' && record.hospital.trim()) {
    parts.push(record.hospital.trim())
  }
  if (typeof record.day === 'string' && record.day.trim()) {
    parts.push(record.day.trim())
  }
  if (typeof record.time === 'string' && record.time.trim()) {
    parts.push(record.time.trim())
  } else if (
    typeof record.start_time === 'string' &&
    record.start_time.trim()
  ) {
    const end =
      typeof record.end_time === 'string' && record.end_time.trim()
        ? ` – ${record.end_time.trim()}`
        : ''
    parts.push(`${record.start_time.trim()}${end}`)
  }
  if (typeof record.summary === 'string' && record.summary.trim()) {
    parts.push(record.summary.trim())
  }
  return parts.length > 0 ? parts.join(' · ') : null
}

export function getStagedChangeDisplayName(change: StagedChange): string {
  const payload = change.proposedPayload
  if (change.entityType === 'doctor_profile') {
    return (
      readString(payload, 'canonical_name') ??
      readString(payload, 'full_name') ??
      'Unnamed doctor profile'
    )
  }
  const hospitalName =
    readString(payload, 'hospital_name') ?? 'Unnamed hospital'
  const branchName = readString(payload, 'branch_name')
  return branchName ? `${hospitalName} — ${branchName}` : hospitalName
}

export function getStagedChangeSpecialtySummary(
  change: StagedChange,
  specialtyByCode: Map<string, Specialty>,
): string {
  if (change.entityType === 'hospital_branch') {
    return 'Hospital location'
  }
  const names = change.resolvedSpecialtyCodes.map((code) => {
    const spec = specialtyByCode.get(code.toLowerCase())
    return spec ? getSpecialtyName(spec) : code
  })
  if (names.length > 0) {
    return names.join(', ')
  }
  if (change.unmappedSpecialtyLabels.length > 0) {
    return `${change.unmappedSpecialtyLabels[0]} (needs specialty match)`
  }
  return 'Specialty not listed'
}

export function getStagedChangeSummaryLine(change: StagedChange): string {
  const diffKeys = Object.keys(change.diffFields)
  if (change.duplicateCandidates.length > 0) {
    const top = change.duplicateCandidates[0]
    return `May match existing listing for ${top.canonicalName} (${Math.round(top.similarity * 100)}% name similarity)`
  }
  if (change.unmappedSpecialtyLabels.length > 0) {
    return `Unrecognized specialty label "${change.unmappedSpecialtyLabels[0]}" needs to be matched before publishing`
  }
  if (change.changeType === 'update' && diffKeys.length > 0) {
    const count = diffKeys.length
    return `${count} ${count === 1 ? 'field changed' : 'fields changed'} since the last check`
  }
  if (change.entityType === 'hospital_branch') {
    const city = readString(change.proposedPayload, 'city')
    return city
      ? `New hospital branch listing in ${city}`
      : 'New hospital branch listing ready for review'
  }
  const hospital = readString(change.proposedPayload, 'hospital_name')
  return hospital
    ? `New doctor listing found at ${hospital}`
    : 'New doctor listing ready for review'
}

export function buildComparisonRows(
  change: StagedChange,
  specialtyByCode: Map<string, Specialty>,
): ComparisonRow[] {
  const payload = change.proposedPayload
  const diffs = change.diffFields
  const rows: ComparisonRow[] = []

  if (change.entityType === 'doctor_profile') {
    const addField = (
      diffKey: string,
      label: string,
      fallbackValue: string | null,
      isSpecialtyList = false,
    ) => {
      const diff = diffs[diffKey]
      if (diff) {
        const beforeStr = formatDiffValue(
          diff.before,
          specialtyByCode,
          isSpecialtyList,
        )
        const afterStr =
          formatDiffValue(diff.after, specialtyByCode, isSpecialtyList) ??
          fallbackValue ??
          'Removed'
        rows.push({
          key: diffKey,
          label,
          currentValue: beforeStr,
          incomingValue: afterStr,
          changed: true,
        })
      } else if (fallbackValue) {
        rows.push({
          key: diffKey,
          label,
          currentValue: null,
          incomingValue: fallbackValue,
          changed: change.changeType === 'new',
        })
      }
    }

    addField(
      'canonical_name',
      'Doctor name',
      readString(payload, 'canonical_name'),
    )
    addField('title', 'Role / title', readString(payload, 'title'))
    addField(
      'qualifications_text',
      'Qualifications',
      readString(payload, 'qualifications_raw'),
    )

    const resolvedNames = change.resolvedSpecialtyCodes
      .map((code) => {
        const spec = specialtyByCode.get(code.toLowerCase())
        return spec ? getSpecialtyName(spec) : code
      })
      .filter(Boolean)
    const specialtyFallback =
      resolvedNames.length > 0
        ? resolvedNames.join(', ')
        : change.unmappedSpecialtyLabels.length > 0
          ? `${change.unmappedSpecialtyLabels.join(', ')} (not yet matched)`
          : null
    addField('specialty_codes', 'Specialties', specialtyFallback, true)

    const hospitalName = readString(payload, 'hospital_name')
    const branchName = readString(payload, 'branch_name')
    const affiliationFallback = hospitalName
      ? branchName
        ? `${hospitalName} (${branchName})`
        : hospitalName
      : null
    addField('affiliations', 'Hospital affiliation', affiliationFallback)

    const scheduleFallback = formatDiffValue(
      payload.published_schedules ?? payload.schedule_summary,
      specialtyByCode,
    )
    addField('published_schedules', 'Clinic schedule', scheduleFallback)

    addField(
      'slmc_number',
      'SLMC registration',
      readString(payload, 'slmc_number'),
    )
    addField(
      'booking_url',
      'Channeling page',
      readString(payload, 'booking_url'),
    )
  } else {
    const hospitalFields: Array<[string, string, string]> = [
      ['hospital_name', 'Hospital name', 'hospital_name'],
      ['branch_name', 'Branch', 'branch_name'],
      ['address', 'Address', 'address'],
      ['city', 'City', 'city'],
      ['district', 'District', 'district'],
      ['phone', 'Phone', 'phone'],
      ['website_url', 'Website', 'website_url'],
      ['default_booking_url', 'Channeling page', 'default_booking_url'],
    ]

    for (const [diffKey, label, payloadKey] of hospitalFields) {
      const diff = diffs[diffKey]
      const fallback = readString(payload, payloadKey)
      if (diff) {
        rows.push({
          key: diffKey,
          label,
          currentValue: formatDiffValue(diff.before, specialtyByCode),
          incomingValue:
            formatDiffValue(diff.after, specialtyByCode) ??
            fallback ??
            'Removed',
          changed: true,
        })
      } else if (fallback) {
        rows.push({
          key: diffKey,
          label,
          currentValue: null,
          incomingValue: fallback,
          changed: change.changeType === 'new',
        })
      }
    }
  }

  return rows
}
