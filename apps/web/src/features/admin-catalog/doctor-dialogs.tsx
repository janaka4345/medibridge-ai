import {
  AlertTriangle,
  Building2,
  CalendarClock,
  Plus,
  ShieldCheck,
} from 'lucide-react'
import { useEffect, useState } from 'react'

import type {
  CreateDoctorPayload,
  CreateSchedulePayload,
  UpdateDoctorPayload,
  UpdateSchedulePayload,
  UpsertAffiliationPayload,
  VerifyDoctorPayload,
} from './api'
import {
  validateDoctorForm,
  validateScheduleForm,
  validateSuppressionReason,
  validateVerifySlmcForm,
} from './validation'
import {
  DAY_OF_WEEK_LABELS,
  formatDayOfWeek,
  formatFeeRange,
  formatTimeRange,
  getHospitalDisplayName,
  getSpecialtyName,
  normalizeTimeToSeconds,
} from '@/features/directory/formatters'
import type {
  DoctorProfile,
  Hospital,
  PublicationStatus,
  SlmcRegisterType,
  Specialty,
  VerificationMethod,
} from '@/features/directory/types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'

const SELECT_CLASS =
  'flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm shadow-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50'

interface DoctorFormDialogProps {
  open: boolean
  doctor: DoctorProfile | null
  specialties: Specialty[]
  isSubmitting: boolean
  serverError: string | null
  onClose: () => void
  onCreate: (payload: CreateDoctorPayload) => Promise<void>
  onUpdate: (doctorId: string, payload: UpdateDoctorPayload) => Promise<void>
}

export function DoctorFormDialog({
  open,
  doctor,
  specialties,
  isSubmitting,
  serverError,
  onClose,
  onCreate,
  onUpdate,
}: DoctorFormDialogProps) {
  const isEditing = doctor !== null
  const [canonicalName, setCanonicalName] = useState('')
  const [title, setTitle] = useState('')
  const [qualificationsText, setQualificationsText] = useState('')
  const [primarySpecialtyCode, setPrimarySpecialtyCode] = useState('')
  const [secondarySpecialtyCodes, setSecondarySpecialtyCodes] = useState<
    string[]
  >([])
  const [publicationStatus, setPublicationStatus] =
    useState<PublicationStatus>('active')
  const [reason, setReason] = useState('')
  const [errors, setErrors] = useState<Record<string, string | undefined>>({})

  useEffect(() => {
    if (!open) return
    if (doctor) {
      setCanonicalName(doctor.canonicalName)
      setTitle(doctor.title ?? '')
      setQualificationsText(doctor.qualificationsText ?? '')
      const primary =
        doctor.specialties.find((s) => s.isPrimary)?.specialty.code ??
        (doctor.specialties.length > 0
          ? doctor.specialties[0].specialty.code
          : '')
      setPrimarySpecialtyCode(primary)
      setSecondarySpecialtyCodes(
        doctor.specialties
          .filter((s) => s.specialty.code !== primary)
          .map((s) => s.specialty.code),
      )
      setPublicationStatus(doctor.publicationStatus)
      setReason('')
    } else {
      setCanonicalName('')
      setTitle('')
      setQualificationsText('')
      setPrimarySpecialtyCode(specialties[0]?.code ?? '')
      setSecondarySpecialtyCodes([])
      setPublicationStatus('active')
      setReason('Added doctor to directory')
    }
    setErrors({})
  }, [open, doctor, specialties])

  function toggleSecondary(code: string) {
    setSecondarySpecialtyCodes((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code],
    )
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    const validationErrors = validateDoctorForm({
      canonicalName,
      title,
      qualificationsText,
      primarySpecialtyCode,
      secondarySpecialtyCodes,
      publicationStatus,
      reason,
    })
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors)
      return
    }
    setErrors({})

    const specialtyPayload = [
      { code: primarySpecialtyCode, isPrimary: true },
      ...secondarySpecialtyCodes
        .filter((c) => c !== primarySpecialtyCode)
        .map((code) => ({ code, isPrimary: false })),
    ]

    const payload = {
      canonicalName: canonicalName.trim(),
      title: title.trim() || null,
      qualificationsText: qualificationsText.trim() || null,
      publicationStatus,
      specialties: specialtyPayload,
      reason: reason.trim(),
    }

    if (isEditing) {
      await onUpdate(doctor.id, payload)
    } else {
      await onCreate(payload)
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(nextOpen) => {
        if (!nextOpen) onClose()
      }}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {isEditing ? 'Edit Doctor Profile' : 'Add New Doctor'}
          </DialogTitle>
          <DialogDescription>
            {isEditing
              ? 'Update profile details and specialties. Every change is saved to the change history.'
              : 'Create a new doctor profile in the Sri Lanka directory.'}
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div className="space-y-1.5">
            <label
              htmlFor="admin-doctor-name"
              className="text-xs font-medium text-foreground"
            >
              Full name *
            </label>
            <Input
              id="admin-doctor-name"
              value={canonicalName}
              onChange={(e) => setCanonicalName(e.target.value)}
              placeholder="e.g. Dr. Chamara Silva"
            />
            {errors.canonicalName ? (
              <p role="alert" className="text-xs text-destructive">
                {errors.canonicalName}
              </p>
            ) : null}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor="admin-doctor-title"
                className="text-xs font-medium text-foreground"
              >
                Role or title
              </label>
              <Input
                id="admin-doctor-title"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Consultant Cardiologist"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="admin-doctor-visibility"
                className="text-xs font-medium text-foreground"
              >
                Directory visibility
              </label>
              <select
                id="admin-doctor-visibility"
                value={publicationStatus}
                onChange={(e) =>
                  setPublicationStatus(e.target.value as PublicationStatus)
                }
                disabled={publicationStatus === 'suppressed_opt_out'}
                className={SELECT_CLASS}
              >
                <option value="active">Published (visible to patients)</option>
                <option value="hidden">Hidden from public search</option>
                {publicationStatus === 'suppressed_opt_out' ? (
                  <option value="suppressed_opt_out">
                    Removed by opt-out request
                  </option>
                ) : null}
              </select>
            </div>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="admin-doctor-qualifications"
              className="text-xs font-medium text-foreground"
            >
              Qualifications
            </label>
            <Input
              id="admin-doctor-qualifications"
              value={qualificationsText}
              onChange={(e) => setQualificationsText(e.target.value)}
              placeholder="e.g. MBBS (Colombo), MD (Medicine), MRCP (UK)"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="admin-doctor-primary-specialty"
              className="text-xs font-medium text-foreground"
            >
              Primary specialty *
            </label>
            <select
              id="admin-doctor-primary-specialty"
              value={primarySpecialtyCode}
              onChange={(e) => setPrimarySpecialtyCode(e.target.value)}
              className={SELECT_CLASS}
            >
              <option value="">Select primary specialty...</option>
              {specialties.map((spec) => (
                <option key={spec.id} value={spec.code}>
                  {getSpecialtyName(spec)}
                </option>
              ))}
            </select>
            {errors.primarySpecialtyCode ? (
              <p role="alert" className="text-xs text-destructive">
                {errors.primarySpecialtyCode}
              </p>
            ) : null}
          </div>

          <fieldset className="space-y-2">
            <legend className="text-xs font-medium text-foreground">
              Additional specialties (optional)
            </legend>
            <div className="flex max-h-28 flex-wrap gap-1.5 overflow-y-auto rounded-lg border border-border p-2">
              {specialties
                .filter((s) => s.code !== primarySpecialtyCode)
                .map((spec) => {
                  const checked = secondarySpecialtyCodes.includes(spec.code)
                  return (
                    <label
                      key={spec.id}
                      className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-border bg-muted/40 px-2 py-1 text-xs"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleSecondary(spec.code)}
                        className="size-3.5 accent-primary"
                      />
                      {getSpecialtyName(spec)}
                    </label>
                  )
                })}
            </div>
          </fieldset>

          <div className="space-y-1.5">
            <label
              htmlFor="admin-doctor-reason"
              className="text-xs font-medium text-foreground"
            >
              Reason for change *
            </label>
            <Textarea
              id="admin-doctor-reason"
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g. Updated qualifications from hospital directory"
            />
            {errors.reason ? (
              <p role="alert" className="text-xs text-destructive">
                {errors.reason}
              </p>
            ) : null}
          </div>

          {serverError ? (
            <p role="alert" className="text-xs text-destructive">
              {serverError}
            </p>
          ) : null}

          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting
                ? 'Saving...'
                : isEditing
                  ? 'Save Changes'
                  : 'Create Doctor'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

interface VerifySlmcDialogProps {
  doctor: DoctorProfile | null
  isSubmitting: boolean
  serverError: string | null
  onClose: () => void
  onSubmit: (doctorId: string, payload: VerifyDoctorPayload) => Promise<void>
}

export function VerifySlmcDialog({
  doctor,
  isSubmitting,
  serverError,
  onClose,
  onSubmit,
}: VerifySlmcDialogProps) {
  const [slmcNumber, setSlmcNumber] = useState('')
  const [slmcRegisterType, setSlmcRegisterType] = useState<
    '' | SlmcRegisterType
  >('')
  const [verificationMethod, setVerificationMethod] =
    useState<VerificationMethod>('manual_slmc_lookup')
  const [reason, setReason] = useState('')
  const [errors, setErrors] = useState<Record<string, string | undefined>>({})

  useEffect(() => {
    if (!doctor) return
    setSlmcNumber(doctor.slmcNumber ?? '')
    setSlmcRegisterType(doctor.slmcRegisterType ?? 'specialist')
    setVerificationMethod(doctor.verificationMethod ?? 'manual_slmc_lookup')
    setReason('Confirmed against Sri Lanka Medical Council register')
    setErrors({})
  }, [doctor])

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    if (!doctor) return
    const validationErrors = validateVerifySlmcForm({
      slmcNumber,
      slmcRegisterType,
      verificationMethod,
      reason,
    })
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors)
      return
    }
    setErrors({})
    await onSubmit(doctor.id, {
      slmcNumber: slmcNumber.trim(),
      slmcRegisterType: slmcRegisterType as SlmcRegisterType,
      verificationMethod,
      reason: reason.trim(),
    })
  }

  return (
    <Dialog
      open={doctor !== null}
      onOpenChange={(open) => {
        if (!open) onClose()
      }}
    >
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <ShieldCheck
              className="size-4 text-emerald-700"
              aria-hidden="true"
            />
            Verify SLMC Registration
          </DialogTitle>
          <DialogDescription>
            Confirm Sri Lanka Medical Council registration for{' '}
            <strong>{doctor?.canonicalName}</strong>.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div className="space-y-1.5">
            <label
              htmlFor="verify-slmc-number"
              className="text-xs font-medium text-foreground"
            >
              SLMC registration number *
            </label>
            <Input
              id="verify-slmc-number"
              value={slmcNumber}
              onChange={(e) => setSlmcNumber(e.target.value)}
              placeholder="e.g. SLMC-SPEC-4512"
            />
            {errors.slmcNumber ? (
              <p role="alert" className="text-xs text-destructive">
                {errors.slmcNumber}
              </p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="verify-register-type"
              className="text-xs font-medium text-foreground"
            >
              SLMC register type *
            </label>
            <select
              id="verify-register-type"
              value={slmcRegisterType}
              onChange={(e) =>
                setSlmcRegisterType(e.target.value as '' | SlmcRegisterType)
              }
              className={SELECT_CLASS}
            >
              <option value="">Select register type...</option>
              <option value="specialist">Specialist Register</option>
              <option value="general">General Register</option>
            </select>
            {errors.slmcRegisterType ? (
              <p role="alert" className="text-xs text-destructive">
                {errors.slmcRegisterType}
              </p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="verify-method"
              className="text-xs font-medium text-foreground"
            >
              How was this checked?
            </label>
            <select
              id="verify-method"
              value={verificationMethod}
              onChange={(e) =>
                setVerificationMethod(e.target.value as VerificationMethod)
              }
              className={SELECT_CLASS}
            >
              <option value="manual_slmc_lookup">
                Manual SLMC register check
              </option>
              <option value="hospital_attestation">
                Hospital confirmation
              </option>
              <option value="slmc_data_feed">
                Official SLMC register feed
              </option>
            </select>
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="verify-reason"
              className="text-xs font-medium text-foreground"
            >
              Verification note *
            </label>
            <Textarea
              id="verify-reason"
              rows={2}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
            {errors.reason ? (
              <p role="alert" className="text-xs text-destructive">
                {errors.reason}
              </p>
            ) : null}
          </div>

          {serverError ? (
            <p role="alert" className="text-xs text-destructive">
              {serverError}
            </p>
          ) : null}

          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Verifying...' : 'Confirm Verification'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

interface SuppressDoctorDialogProps {
  doctor: DoctorProfile | null
  isSubmitting: boolean
  serverError: string | null
  onClose: () => void
  onConfirm: (doctorId: string, reason: string) => Promise<void>
}

export function SuppressDoctorDialog({
  doctor,
  isSubmitting,
  serverError,
  onClose,
  onConfirm,
}: SuppressDoctorDialogProps) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!doctor) return
    setReason('')
    setError(null)
  }, [doctor])

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    if (!doctor) return
    const err = validateSuppressionReason(reason)
    if (err) {
      setError(err)
      return
    }
    setError(null)
    await onConfirm(doctor.id, reason.trim())
  }

  return (
    <Dialog
      open={doctor !== null}
      onOpenChange={(open) => {
        if (!open) onClose()
      }}
    >
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-destructive">
            <AlertTriangle className="size-4" aria-hidden="true" />
            Remove Doctor Profile (Privacy Opt-Out)
          </DialogTitle>
          <DialogDescription>
            This permanently removes <strong>{doctor?.canonicalName}</strong>{' '}
            from public search results and prevents future hospital updates from
            re-listing this profile.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div className="space-y-1.5">
            <label
              htmlFor="suppress-reason"
              className="text-xs font-medium text-foreground"
            >
              Reason for removal *
            </label>
            <Textarea
              id="suppress-reason"
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g. Written opt-out request received from doctor under PDPA"
            />
            {error ? (
              <p role="alert" className="text-xs text-destructive">
                {error}
              </p>
            ) : null}
          </div>

          {serverError ? (
            <p role="alert" className="text-xs text-destructive">
              {serverError}
            </p>
          ) : null}

          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" variant="destructive" disabled={isSubmitting}>
              {isSubmitting ? 'Removing...' : 'Confirm Opt-Out Removal'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

interface AffiliationsAndSchedulesDialogProps {
  doctor: DoctorProfile | null
  hospitals: Hospital[]
  isSubmitting: boolean
  serverError: string | null
  onClose: () => void
  onUpsertAffiliation: (
    doctorId: string,
    payload: UpsertAffiliationPayload,
  ) => Promise<void>
  onCreateSchedule: (
    affiliationId: string,
    payload: CreateSchedulePayload,
  ) => Promise<void>
  onToggleScheduleActive: (
    scheduleId: string,
    payload: UpdateSchedulePayload,
  ) => Promise<void>
}

export function AffiliationsAndSchedulesDialog({
  doctor,
  hospitals,
  isSubmitting,
  serverError,
  onClose,
  onUpsertAffiliation,
  onCreateSchedule,
  onToggleScheduleActive,
}: AffiliationsAndSchedulesDialogProps) {
  const [hospitalId, setHospitalId] = useState('')
  const [bookingUrl, setBookingUrl] = useState('')
  const [consultationNotes, setConsultationNotes] = useState('')
  const [affReason, setAffReason] = useState('Added hospital affiliation')
  const [affError, setAffError] = useState<string | null>(null)

  const [activeAffiliationId, setActiveAffiliationId] = useState<string | null>(
    null,
  )
  const [dayOfWeek, setDayOfWeek] = useState('0')
  const [startTime, setStartTime] = useState('16:00')
  const [endTime, setEndTime] = useState('18:00')
  const [feeMinLkr, setFeeMinLkr] = useState('')
  const [feeMaxLkr, setFeeMaxLkr] = useState('')
  const [schedBookingUrl, setSchedBookingUrl] = useState('')
  const [schedReason, setSchedReason] = useState('Added published schedule')
  const [schedErrors, setSchedErrors] = useState<
    Record<string, string | undefined>
  >({})

  useEffect(() => {
    if (!doctor) return
    setHospitalId(hospitals[0]?.id ?? '')
    setBookingUrl('')
    setConsultationNotes('')
    setAffReason('Added hospital affiliation')
    setAffError(null)
    setActiveAffiliationId(null)
    setSchedErrors({})
  }, [doctor, hospitals])

  async function handleAddAffiliation(event: React.FormEvent) {
    event.preventDefault()
    if (!doctor) return
    if (!hospitalId) {
      setAffError('Please choose a hospital.')
      return
    }
    if (affReason.trim().length < 3) {
      setAffError('Please enter a short reason (at least 3 characters).')
      return
    }
    setAffError(null)
    await onUpsertAffiliation(doctor.id, {
      hospitalId,
      bookingUrl: bookingUrl.trim() || null,
      consultationNotes: consultationNotes.trim() || null,
      isActive: true,
      reason: affReason.trim(),
    })
    setBookingUrl('')
    setConsultationNotes('')
  }

  async function handleAddSchedule(event: React.FormEvent) {
    event.preventDefault()
    if (!activeAffiliationId) return
    const validationErrors = validateScheduleForm({
      dayOfWeek,
      startTime,
      endTime,
      feeMinLkr,
      feeMaxLkr,
      bookingUrl: schedBookingUrl,
      reason: schedReason,
    })
    if (Object.keys(validationErrors).length > 0) {
      setSchedErrors(validationErrors)
      return
    }
    setSchedErrors({})
    await onCreateSchedule(activeAffiliationId, {
      dayOfWeek: Number(dayOfWeek),
      startTime: normalizeTimeToSeconds(startTime),
      endTime: endTime ? normalizeTimeToSeconds(endTime) : null,
      feeMinLkr: feeMinLkr.trim() !== '' ? Number(feeMinLkr) : null,
      feeMaxLkr: feeMaxLkr.trim() !== '' ? Number(feeMaxLkr) : null,
      bookingUrl: schedBookingUrl.trim() || null,
      reason: schedReason.trim(),
    })
    setActiveAffiliationId(null)
  }

  return (
    <Dialog
      open={doctor !== null}
      onOpenChange={(open) => {
        if (!open) onClose()
      }}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>
            Hospitals &amp; Published Schedules — {doctor?.canonicalName}
          </DialogTitle>
          <DialogDescription>
            Link hospitals where this doctor consults and maintain published
            clinic times.
          </DialogDescription>
        </DialogHeader>

        {serverError ? (
          <p role="alert" className="text-xs text-destructive">
            {serverError}
          </p>
        ) : null}

        <div className="space-y-5">
          {/* Existing Affiliations */}
          <section className="space-y-3">
            <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
              Current Hospital Listings
            </h3>
            {doctor && doctor.affiliations.length > 0 ? (
              doctor.affiliations.map((aff) => (
                <div
                  key={aff.id}
                  className="space-y-2.5 rounded-xl border border-border p-3.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Building2
                        className="size-4 text-primary"
                        aria-hidden="true"
                      />
                      <span className="text-sm font-medium">
                        {getHospitalDisplayName(aff.hospital)}
                      </span>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      className="h-7 gap-1 text-xs"
                      onClick={() =>
                        setActiveAffiliationId(
                          activeAffiliationId === aff.id ? null : aff.id,
                        )
                      }
                    >
                      <Plus className="size-3" aria-hidden="true" />
                      Add Schedule
                    </Button>
                  </div>

                  {aff.schedules.length > 0 ? (
                    <ul className="space-y-1.5">
                      {aff.schedules.map((sched) => {
                        const feeRange = formatFeeRange(
                          sched.feeMinLkr,
                          sched.feeMaxLkr,
                        )
                        return (
                          <li
                            key={sched.id}
                            className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-muted/40 px-3 py-2 text-xs"
                          >
                            <div className="flex flex-wrap items-center gap-2">
                              <CalendarClock
                                className="size-3.5 text-primary"
                                aria-hidden="true"
                              />
                              <span className="font-medium">
                                {formatDayOfWeek(sched.dayOfWeek)}
                              </span>
                              <span>
                                {formatTimeRange(
                                  sched.startTime,
                                  sched.endTime,
                                )}
                              </span>
                              {feeRange ? (
                                <span className="text-muted-foreground">
                                  · {feeRange}
                                </span>
                              ) : null}
                              {!sched.isActive ? (
                                <Badge
                                  variant="outline"
                                  className="text-[10px]"
                                >
                                  Hidden
                                </Badge>
                              ) : null}
                              {sched.freshness !== 'fresh' ? (
                                <Badge
                                  variant="outline"
                                  className="text-[10px]"
                                >
                                  {sched.freshness === 'stale'
                                    ? 'May be outdated'
                                    : 'Expired (>90d)'}
                                </Badge>
                              ) : null}
                            </div>

                            <Button
                              type="button"
                              size="sm"
                              variant="ghost"
                              className="h-7 text-xs"
                              disabled={isSubmitting}
                              onClick={() =>
                                void onToggleScheduleActive(sched.id, {
                                  isActive: !sched.isActive,
                                  reason: sched.isActive
                                    ? 'Deactivated schedule from admin catalog'
                                    : 'Reactivated schedule from admin catalog',
                                })
                              }
                            >
                              {sched.isActive ? 'Hide' : 'Restore'}
                            </Button>
                          </li>
                        )
                      })}
                    </ul>
                  ) : (
                    <p className="text-xs text-muted-foreground">
                      No published schedules recorded for this hospital yet.
                    </p>
                  )}

                  {activeAffiliationId === aff.id ? (
                    <form
                      onSubmit={(e) => void handleAddSchedule(e)}
                      className="mt-2 space-y-3 rounded-lg border border-border bg-muted/20 p-3"
                    >
                      <p className="text-xs font-medium">
                        New Published Schedule
                      </p>
                      <div className="grid gap-2.5 sm:grid-cols-3">
                        <div className="space-y-1">
                          <label
                            htmlFor="sched-day"
                            className="text-[11px] font-medium"
                          >
                            Day of week
                          </label>
                          <select
                            id="sched-day"
                            value={dayOfWeek}
                            onChange={(e) => setDayOfWeek(e.target.value)}
                            className={SELECT_CLASS}
                          >
                            {DAY_OF_WEEK_LABELS.map((label, idx) => (
                              <option key={label} value={idx}>
                                {label}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="space-y-1">
                          <label
                            htmlFor="sched-start"
                            className="text-[11px] font-medium"
                          >
                            Start time *
                          </label>
                          <Input
                            id="sched-start"
                            type="time"
                            value={startTime}
                            onChange={(e) => setStartTime(e.target.value)}
                          />
                          {schedErrors.startTime ? (
                            <p
                              role="alert"
                              className="text-[11px] text-destructive"
                            >
                              {schedErrors.startTime}
                            </p>
                          ) : null}
                        </div>
                        <div className="space-y-1">
                          <label
                            htmlFor="sched-end"
                            className="text-[11px] font-medium"
                          >
                            End time
                          </label>
                          <Input
                            id="sched-end"
                            type="time"
                            value={endTime}
                            onChange={(e) => setEndTime(e.target.value)}
                          />
                          {schedErrors.endTime ? (
                            <p
                              role="alert"
                              className="text-[11px] text-destructive"
                            >
                              {schedErrors.endTime}
                            </p>
                          ) : null}
                        </div>
                      </div>

                      <div className="grid gap-2.5 sm:grid-cols-2">
                        <div className="space-y-1">
                          <label
                            htmlFor="sched-fee-min"
                            className="text-[11px] font-medium"
                          >
                            Minimum fee (LKR)
                          </label>
                          <Input
                            id="sched-fee-min"
                            type="number"
                            min={0}
                            value={feeMinLkr}
                            onChange={(e) => setFeeMinLkr(e.target.value)}
                            placeholder="e.g. 3000"
                          />
                        </div>
                        <div className="space-y-1">
                          <label
                            htmlFor="sched-fee-max"
                            className="text-[11px] font-medium"
                          >
                            Maximum fee (LKR)
                          </label>
                          <Input
                            id="sched-fee-max"
                            type="number"
                            min={0}
                            value={feeMaxLkr}
                            onChange={(e) => setFeeMaxLkr(e.target.value)}
                            placeholder="e.g. 4000"
                          />
                          {schedErrors.feeMaxLkr ? (
                            <p
                              role="alert"
                              className="text-[11px] text-destructive"
                            >
                              {schedErrors.feeMaxLkr}
                            </p>
                          ) : null}
                        </div>
                      </div>

                      <div className="space-y-1">
                        <label
                          htmlFor="sched-booking-url"
                          className="text-[11px] font-medium"
                        >
                          Hospital channeling page (optional)
                        </label>
                        <Input
                          id="sched-booking-url"
                          type="url"
                          value={schedBookingUrl}
                          onChange={(e) => setSchedBookingUrl(e.target.value)}
                          placeholder="https://..."
                        />
                      </div>

                      <div className="space-y-1">
                        <label
                          htmlFor="sched-reason"
                          className="text-[11px] font-medium"
                        >
                          Reason for update *
                        </label>
                        <Input
                          id="sched-reason"
                          value={schedReason}
                          onChange={(e) => setSchedReason(e.target.value)}
                        />
                        {schedErrors.reason ? (
                          <p
                            role="alert"
                            className="text-[11px] text-destructive"
                          >
                            {schedErrors.reason}
                          </p>
                        ) : null}
                      </div>

                      <div className="flex justify-end gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() => setActiveAffiliationId(null)}
                        >
                          Cancel
                        </Button>
                        <Button type="submit" size="sm" disabled={isSubmitting}>
                          Save Schedule
                        </Button>
                      </div>
                    </form>
                  ) : null}
                </div>
              ))
            ) : (
              <p className="text-xs text-muted-foreground">
                This doctor is not linked to any hospitals yet.
              </p>
            )}
          </section>

          {/* Add Hospital Affiliation */}
          <form
            onSubmit={(e) => void handleAddAffiliation(e)}
            className="space-y-3 rounded-xl border border-border bg-muted/20 p-4"
          >
            <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
              Add or Update Hospital Affiliation
            </h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <label
                  htmlFor="aff-hospital-select"
                  className="text-xs font-medium"
                >
                  Hospital *
                </label>
                <select
                  id="aff-hospital-select"
                  value={hospitalId}
                  onChange={(e) => setHospitalId(e.target.value)}
                  className={SELECT_CLASS}
                >
                  <option value="">Choose a hospital...</option>
                  {hospitals.map((h) => (
                    <option key={h.id} value={h.id}>
                      {getHospitalDisplayName(h)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <label
                  htmlFor="aff-booking-url"
                  className="text-xs font-medium"
                >
                  Channeling page website
                </label>
                <Input
                  id="aff-booking-url"
                  type="url"
                  value={bookingUrl}
                  onChange={(e) => setBookingUrl(e.target.value)}
                  placeholder="https://..."
                />
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <label htmlFor="aff-notes" className="text-xs font-medium">
                  Consultation notes
                </label>
                <Input
                  id="aff-notes"
                  value={consultationNotes}
                  onChange={(e) => setConsultationNotes(e.target.value)}
                  placeholder="e.g. By appointment only"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="aff-reason" className="text-xs font-medium">
                  Reason for change *
                </label>
                <Input
                  id="aff-reason"
                  value={affReason}
                  onChange={(e) => setAffReason(e.target.value)}
                />
              </div>
            </div>
            {affError ? (
              <p role="alert" className="text-xs text-destructive">
                {affError}
              </p>
            ) : null}
            <div className="flex justify-end">
              <Button type="submit" size="sm" disabled={isSubmitting}>
                Save Hospital Link
              </Button>
            </div>
          </form>
        </div>
      </DialogContent>
    </Dialog>
  )
}
