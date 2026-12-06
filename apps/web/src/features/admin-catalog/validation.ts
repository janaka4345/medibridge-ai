import type {
  PublicationStatus,
  SlmcRegisterType,
  VerificationMethod,
} from '@/features/directory/types'

export type FieldErrors<T extends string> = Partial<Record<T, string>>

export interface DoctorFormValues {
  canonicalName: string
  title: string
  qualificationsText: string
  primarySpecialtyCode: string
  secondarySpecialtyCodes: string[]
  publicationStatus: PublicationStatus
  reason: string
}

export function validateDoctorForm(
  values: DoctorFormValues,
): FieldErrors<'canonicalName' | 'primarySpecialtyCode' | 'reason'> {
  const errors: FieldErrors<
    'canonicalName' | 'primarySpecialtyCode' | 'reason'
  > = {}
  if (values.canonicalName.trim().length < 2) {
    errors.canonicalName =
      'Please enter the doctor’s full name (at least 2 characters).'
  }
  if (!values.primarySpecialtyCode.trim()) {
    errors.primarySpecialtyCode = 'Please choose a primary medical specialty.'
  }
  if (values.reason.trim().length < 3) {
    errors.reason =
      'Please enter a short reason for this change (at least 3 characters).'
  }
  return errors
}

export interface VerifySlmcFormValues {
  slmcNumber: string
  slmcRegisterType: '' | SlmcRegisterType
  verificationMethod: VerificationMethod
  reason: string
}

export function validateVerifySlmcForm(
  values: VerifySlmcFormValues,
): FieldErrors<'slmcNumber' | 'slmcRegisterType' | 'reason'> {
  const errors: FieldErrors<'slmcNumber' | 'slmcRegisterType' | 'reason'> = {}
  if (values.slmcNumber.trim().length < 2) {
    errors.slmcNumber = 'Please enter a valid SLMC registration number.'
  }
  if (!values.slmcRegisterType) {
    errors.slmcRegisterType =
      'Please select General Register or Specialist Register.'
  }
  if (values.reason.trim().length < 3) {
    errors.reason =
      'Please record a brief verification note (at least 3 characters).'
  }
  return errors
}

export function validateSuppressionReason(reason: string): string | null {
  if (reason.trim().length < 3) {
    return 'Please record the reason for this opt-out removal (at least 3 characters).'
  }
  return null
}

export interface HospitalFormValues {
  nameEn: string
  branchName: string
  address: string
  city: string
  district: string
  province: string
  latitude: string
  longitude: string
  phone: string
  websiteUrl: string
  defaultBookingUrl: string
  reason: string
}

export function validateHospitalForm(
  values: HospitalFormValues,
): FieldErrors<'nameEn' | 'latitude' | 'longitude' | 'reason'> {
  const errors: FieldErrors<'nameEn' | 'latitude' | 'longitude' | 'reason'> = {}
  if (values.nameEn.trim().length < 2) {
    errors.nameEn = 'Please enter the hospital name (at least 2 characters).'
  }

  const hasLat = values.latitude.trim().length > 0
  const hasLng = values.longitude.trim().length > 0
  if (hasLat !== hasLng) {
    errors.latitude =
      'Enter both latitude and longitude together, or leave both blank.'
    errors.longitude =
      'Enter both latitude and longitude together, or leave both blank.'
  } else if (hasLat && hasLng) {
    const lat = Number(values.latitude)
    const lng = Number(values.longitude)
    if (Number.isNaN(lat) || lat < -90 || lat > 90) {
      errors.latitude = 'Latitude must be between -90 and 90.'
    }
    if (Number.isNaN(lng) || lng < -180 || lng > 180) {
      errors.longitude = 'Longitude must be between -180 and 180.'
    }
  }

  if (values.reason.trim().length < 3) {
    errors.reason =
      'Please enter a short reason for this change (at least 3 characters).'
  }
  return errors
}

export interface ScheduleFormValues {
  dayOfWeek: string
  startTime: string
  endTime: string
  feeMinLkr: string
  feeMaxLkr: string
  bookingUrl: string
  reason: string
}

export function validateScheduleForm(
  values: ScheduleFormValues,
): FieldErrors<'startTime' | 'endTime' | 'feeMaxLkr' | 'reason'> {
  const errors: FieldErrors<'startTime' | 'endTime' | 'feeMaxLkr' | 'reason'> =
    {}
  if (!values.startTime.trim()) {
    errors.startTime = 'Please enter a consultation start time.'
  }
  if (
    values.startTime.trim() &&
    values.endTime.trim() &&
    values.endTime <= values.startTime
  ) {
    errors.endTime = 'End time must be later than start time.'
  }
  const minFee =
    values.feeMinLkr.trim() !== '' ? Number(values.feeMinLkr) : null
  const maxFee =
    values.feeMaxLkr.trim() !== '' ? Number(values.feeMaxLkr) : null
  if (
    minFee !== null &&
    maxFee !== null &&
    !Number.isNaN(minFee) &&
    !Number.isNaN(maxFee) &&
    maxFee < minFee
  ) {
    errors.feeMaxLkr = 'Maximum fee cannot be lower than minimum fee.'
  }
  if (values.reason.trim().length < 3) {
    errors.reason = 'Please enter a short reason for this schedule update.'
  }
  return errors
}

export interface AliasFormValues {
  specialtyCode: string
  alias: string
  sourceHint: string
  reason: string
}

export function validateAliasForm(
  values: AliasFormValues,
): FieldErrors<'specialtyCode' | 'alias' | 'reason'> {
  const errors: FieldErrors<'specialtyCode' | 'alias' | 'reason'> = {}
  if (!values.specialtyCode.trim()) {
    errors.specialtyCode = 'Please choose a standard specialty.'
  }
  if (!values.alias.trim()) {
    errors.alias = 'Please enter the alternate name or abbreviation.'
  }
  if (values.reason.trim().length < 3) {
    errors.reason =
      'Please enter a short reason for adding this alternate name.'
  }
  return errors
}
