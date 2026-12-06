import {
  AlertTriangle,
  Building2,
  CalendarClock,
  ExternalLink,
  Phone,
  ShieldCheck,
} from 'lucide-react'

import {
  formatDateShort,
  formatDayOfWeek,
  formatFeeRange,
  formatTimeRange,
  formatUpdatedAgo,
  formatVerificationMethodLabel,
  getHospitalDisplayName,
  getSpecialtyName,
} from './formatters'
import type { DoctorProfile, ExternalRedirectTarget } from './types'
import { VerificationBadge } from './verification-badge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Separator } from '@/components/ui/separator'

interface DoctorProfileDialogProps {
  doctor: DoctorProfile | null
  now?: Date
  onClose: () => void
  onRequestRedirect: (target: ExternalRedirectTarget) => void
}

export function DoctorProfileDialog({
  doctor,
  now,
  onClose,
  onRequestRedirect,
}: DoctorProfileDialogProps) {
  const verifiedDate = formatDateShort(doctor?.verifiedAt ?? null)

  return (
    <Dialog
      open={doctor !== null}
      onOpenChange={(open) => {
        if (!open) {
          onClose()
        }
      }}
    >
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-2xl">
        {doctor ? (
          <>
            <DialogHeader className="space-y-2 pr-8">
              <div className="flex flex-wrap items-center gap-2">
                <DialogTitle className="text-xl font-semibold">
                  {doctor.canonicalName}
                </DialogTitle>
                <VerificationBadge
                  status={doctor.effectiveVerificationStatus}
                  label={doctor.verificationBadgeLabel}
                  slmcRegisterType={doctor.slmcRegisterType}
                />
              </div>
              {doctor.title ? (
                <DialogDescription className="text-sm text-foreground/80">
                  {doctor.title}
                </DialogDescription>
              ) : null}
              {doctor.qualificationsText ? (
                <p className="text-xs text-muted-foreground">
                  {doctor.qualificationsText}
                </p>
              ) : null}
            </DialogHeader>

            <div className="space-y-5 text-sm">
              {/* Specialties */}
              <section className="space-y-2">
                <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  Specialties
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  {doctor.specialties.map((link) => (
                    <Badge
                      key={link.specialty.id}
                      variant={link.isPrimary ? 'default' : 'secondary'}
                    >
                      {getSpecialtyName(link.specialty)}
                      {link.isPrimary ? ' (Primary)' : ''}
                    </Badge>
                  ))}
                </div>
              </section>

              {/* SLMC Verification Details */}
              <section className="rounded-xl border border-border bg-muted/30 p-3.5">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  <ShieldCheck className="size-3.5" aria-hidden="true" />
                  Registration &amp; Verification
                </h3>
                {doctor.effectiveVerificationStatus === 'specialist_verified' ||
                doctor.effectiveVerificationStatus === 'general_verified' ? (
                  <dl className="mt-2 grid gap-1.5 text-xs sm:grid-cols-2">
                    <div>
                      <dt className="text-muted-foreground">SLMC Number</dt>
                      <dd className="font-medium text-foreground">
                        {doctor.slmcNumber ?? 'On file'}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-muted-foreground">Register Type</dt>
                      <dd className="font-medium text-foreground">
                        {doctor.slmcRegisterType === 'specialist'
                          ? 'Specialist Register'
                          : 'General Register'}
                      </dd>
                    </div>
                    {verifiedDate ? (
                      <div>
                        <dt className="text-muted-foreground">Last Verified</dt>
                        <dd className="font-medium text-foreground">
                          {verifiedDate}
                        </dd>
                      </div>
                    ) : null}
                    <div>
                      <dt className="text-muted-foreground">
                        Verification Method
                      </dt>
                      <dd className="font-medium text-foreground">
                        {formatVerificationMethodLabel(
                          doctor.verificationMethod,
                        )}
                      </dd>
                    </div>
                  </dl>
                ) : (
                  <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                    This profile was listed from a hospital directory and has
                    not yet completed SLMC register verification. Please confirm
                    credentials directly with the hospital if needed.
                  </p>
                )}
              </section>

              <Separator />

              {/* Hospitals & Published Schedules */}
              <section className="space-y-3">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                    Hospitals &amp; Published Schedules
                  </h3>
                  <span className="text-[11px] text-muted-foreground">
                    Confirm live slots directly with the hospital
                  </span>
                </div>

                {doctor.affiliations.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No hospital affiliations are currently published.
                  </p>
                ) : (
                  doctor.affiliations.map((aff) => {
                    const hospitalLabel = getHospitalDisplayName(aff.hospital)
                    const destinationUrl =
                      aff.bookingUrl ||
                      aff.hospital.defaultBookingUrl ||
                      aff.hospital.websiteUrl ||
                      ''

                    return (
                      <div
                        key={aff.id}
                        className="space-y-3 rounded-xl border border-border p-4"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div className="space-y-1">
                            <p className="flex items-center gap-1.5 font-medium text-foreground">
                              <Building2
                                className="size-4 text-primary"
                                aria-hidden="true"
                              />
                              {hospitalLabel}
                            </p>
                            {aff.hospital.address ? (
                              <p className="text-xs text-muted-foreground">
                                {aff.hospital.address}
                              </p>
                            ) : null}
                            {aff.hospital.phone ? (
                              <p className="flex items-center gap-1 text-xs text-muted-foreground">
                                <Phone className="size-3" aria-hidden="true" />
                                {aff.hospital.phone}
                              </p>
                            ) : null}
                            {aff.consultationNotes ? (
                              <p className="text-xs text-muted-foreground">
                                Note: {aff.consultationNotes}
                              </p>
                            ) : null}
                          </div>

                          {destinationUrl ? (
                            <Button
                              type="button"
                              size="sm"
                              onClick={() =>
                                onRequestRedirect({
                                  doctorName: doctor.canonicalName,
                                  hospitalName: hospitalLabel,
                                  destinationUrl,
                                })
                              }
                            >
                              Visit Hospital Channeling Page
                              <ExternalLink
                                className="ml-1.5 size-3.5"
                                aria-hidden="true"
                              />
                            </Button>
                          ) : null}
                        </div>

                        {aff.schedules.length > 0 ? (
                          <ul className="space-y-2">
                            {aff.schedules.map((sched) => {
                              const feeText = formatFeeRange(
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
                                    <span className="text-muted-foreground">
                                      {formatTimeRange(
                                        sched.startTime,
                                        sched.endTime,
                                      )}
                                    </span>
                                    {feeText ? (
                                      <span className="font-medium text-foreground">
                                        · {feeText}
                                      </span>
                                    ) : null}
                                  </div>
                                  <div className="flex items-center gap-2">
                                    <span className="text-[11px] text-muted-foreground">
                                      {formatUpdatedAgo(
                                        sched.lastObservedAt,
                                        now,
                                      )}
                                    </span>
                                    {sched.freshness === 'stale' ? (
                                      <Badge
                                        variant="outline"
                                        className="gap-1 border-amber-400 bg-amber-50 px-1.5 py-0 text-[11px] text-amber-900"
                                      >
                                        <AlertTriangle
                                          className="size-3"
                                          aria-hidden="true"
                                        />
                                        {sched.freshnessLabel ??
                                          'May be outdated'}
                                      </Badge>
                                    ) : null}
                                  </div>
                                </li>
                              )
                            })}
                          </ul>
                        ) : (
                          <p className="flex items-center gap-1.5 rounded-lg bg-muted/40 px-3 py-2 text-xs text-muted-foreground">
                            <AlertTriangle
                              className="size-3.5 shrink-0 text-amber-600"
                              aria-hidden="true"
                            />
                            {aff.scheduleNotice ??
                              'Check hospital for current schedule'}
                          </p>
                        )}
                      </div>
                    )
                  })
                )}
              </section>
            </div>
          </>
        ) : null}
      </DialogContent>
    </Dialog>
  )
}
