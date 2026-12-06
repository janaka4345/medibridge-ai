import type {
  DoctorAffiliation,
  Hospital,
  Specialty,
  VerificationMethod,
} from './types'

export const DAY_OF_WEEK_LABELS = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
] as const

export const SRI_LANKA_DISTRICTS = [
  'Ampara',
  'Anuradhapura',
  'Badulla',
  'Batticaloa',
  'Colombo',
  'Galle',
  'Gampaha',
  'Hambantota',
  'Jaffna',
  'Kalutara',
  'Kandy',
  'Kegalle',
  'Kilinochchi',
  'Kurunegala',
  'Mannar',
  'Matale',
  'Matara',
  'Monaragala',
  'Mullaitivu',
  'Nuwara Eliya',
  'Polonnaruwa',
  'Puttalam',
  'Ratnapura',
  'Trincomalee',
  'Vavuniya',
] as const

export function getEnglishName(
  nameI18n: Record<string, string | null>,
  fallback = 'Unnamed',
): string {
  return (
    nameI18n.en?.trim() ||
    Object.values(nameI18n).find((v) => v?.trim()) ||
    fallback
  )
}

export function getSpecialtyName(specialty: Specialty): string {
  return getEnglishName(specialty.nameI18n, specialty.code)
}

export function getHospitalDisplayName(hospital: Hospital): string {
  const base = getEnglishName(hospital.nameI18n, 'Hospital')
  if (hospital.branchName?.trim()) {
    return `${base} (${hospital.branchName.trim()})`
  }
  return base
}

export function formatDayOfWeek(dayOfWeek: number): string {
  return DAY_OF_WEEK_LABELS[dayOfWeek] ?? 'Day'
}

export function formatTime12h(value: string): string {
  const parts = value.split(':')
  if (parts.length < 2) {
    return value
  }
  const hour24 = Number.parseInt(parts[0], 10)
  const minute = Number.parseInt(parts[1], 10)
  if (Number.isNaN(hour24) || Number.isNaN(minute)) {
    return value
  }
  const period = hour24 >= 12 ? 'PM' : 'AM'
  const hour12 = hour24 % 12 === 0 ? 12 : hour24 % 12
  return `${hour12}:${String(minute).padStart(2, '0')} ${period}`
}

export function formatTimeRange(
  startTime: string,
  endTime: string | null,
): string {
  const start = formatTime12h(startTime)
  if (!endTime) {
    return start
  }
  return `${start} – ${formatTime12h(endTime)}`
}

export function formatFeeRange(
  feeMinLkr: number | null,
  feeMaxLkr: number | null,
): string | null {
  if (feeMinLkr === null && feeMaxLkr === null) {
    return null
  }
  const fmt = (n: number) => `LKR ${n.toLocaleString('en-LK')}`
  if (feeMinLkr !== null && feeMaxLkr !== null && feeMinLkr !== feeMaxLkr) {
    return `${fmt(feeMinLkr)} – ${fmt(feeMaxLkr)}`
  }
  return fmt(feeMinLkr ?? feeMaxLkr ?? 0)
}

export function formatUpdatedAgo(
  isoDate: string,
  now: Date = new Date(),
): string {
  const observed = new Date(isoDate)
  if (Number.isNaN(observed.getTime())) {
    return 'Update date unavailable'
  }
  const diffMs = Math.max(0, now.getTime() - observed.getTime())
  const days = Math.floor(diffMs / (1000 * 60 * 60 * 24))
  if (days === 0) {
    return 'Updated today'
  }
  if (days === 1) {
    return 'Updated 1 day ago'
  }
  return `Updated ${days} days ago`
}

export function formatDateShort(isoDate: string | null): string | null {
  if (!isoDate) {
    return null
  }
  const date = new Date(isoDate)
  if (Number.isNaN(date.getTime())) {
    return null
  }
  return date.toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export function formatVerificationMethodLabel(
  method: VerificationMethod | null,
): string {
  switch (method) {
    case 'manual_slmc_lookup':
      return 'Manual SLMC register check'
    case 'hospital_attestation':
      return 'Hospital confirmation'
    case 'slmc_data_feed':
      return 'Official SLMC register feed'
    default:
      return 'Verified record'
  }
}

export function isSafeExternalUrl(
  url: string | null | undefined,
): url is string {
  if (!url) {
    return false
  }
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:'
  } catch {
    return false
  }
}

export function resolveAffiliationBookingUrl(aff: DoctorAffiliation): string {
  return (
    aff.bookingUrl ||
    aff.hospital.defaultBookingUrl ||
    aff.hospital.websiteUrl ||
    ''
  )
}

export function normalizeTimeToSeconds(value: string): string {
  return value.length === 5 ? `${value}:00` : value
}
