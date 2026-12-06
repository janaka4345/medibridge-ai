import {
  AlertTriangle,
  Building2,
  CalendarClock,
  ExternalLink,
  MapPin,
  UserRound,
} from 'lucide-react'

import {
  formatDayOfWeek,
  formatFeeRange,
  formatTimeRange,
  formatUpdatedAgo,
  getHospitalDisplayName,
  getSpecialtyName,
} from './formatters'
import type {
  DoctorProfile,
  DoctorSearchHit,
  ExternalRedirectTarget,
} from './types'
import { VerificationBadge } from './verification-badge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader } from '@/components/ui/card'

interface DoctorCardProps {
  hit: DoctorSearchHit
  now?: Date
  onSelectDoctor: (doctor: DoctorProfile) => void
  onRequestRedirect: (target: ExternalRedirectTarget) => void
}

export function DoctorCard({
  hit,
  now,
  onSelectDoctor,
  onRequestRedirect,
}: DoctorCardProps) {
  const { doctor, nearestDistanceKm } = hit

  return (
    <Card
      data-testid="doctor-card"
      className="flex flex-col justify-between transition-shadow hover:shadow-md"
    >
      <CardHeader className="gap-3 pb-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold tracking-tight text-foreground">
                {doctor.canonicalName}
              </h2>
              {nearestDistanceKm !== null ? (
                <Badge
                  variant="secondary"
                  className="gap-1 text-xs font-normal"
                >
                  <MapPin className="size-3" aria-hidden="true" />
                  {nearestDistanceKm.toFixed(1)} km away
                </Badge>
              ) : null}
            </div>
            {doctor.title ? (
              <p className="text-sm text-muted-foreground">{doctor.title}</p>
            ) : null}
            {doctor.qualificationsText ? (
              <p className="text-xs text-muted-foreground">
                {doctor.qualificationsText}
              </p>
            ) : null}
          </div>

          <VerificationBadge
            status={doctor.effectiveVerificationStatus}
            label={doctor.verificationBadgeLabel}
            slmcRegisterType={doctor.slmcRegisterType}
          />
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {doctor.specialties.map((link) => (
            <Badge
              key={link.specialty.id}
              variant={link.isPrimary ? 'secondary' : 'outline'}
              className="text-xs"
            >
              {getSpecialtyName(link.specialty)}
            </Badge>
          ))}
          {doctor.slmcNumber ? (
            <span className="ml-1 text-xs text-muted-foreground">
              SLMC: {doctor.slmcNumber}
            </span>
          ) : null}
        </div>
      </CardHeader>

      <CardContent className="space-y-3 pb-4">
        {doctor.affiliations.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border p-3 text-xs text-muted-foreground">
            No hospital clinic listings are currently published for this doctor.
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
                className="rounded-xl border border-border/80 bg-muted/30 p-3.5"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="flex items-center gap-1.5 text-sm font-medium text-foreground">
                      <Building2
                        className="size-3.5 text-muted-foreground"
                        aria-hidden="true"
                      />
                      {hospitalLabel}
                    </p>
                    {aff.hospital.city || aff.hospital.district ? (
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {[aff.hospital.city, aff.hospital.district]
                          .filter(Boolean)
                          .join(', ')}
                      </p>
                    ) : null}
                  </div>

                  {destinationUrl ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      className="h-8 gap-1.5 text-xs"
                      onClick={() =>
                        onRequestRedirect({
                          doctorName: doctor.canonicalName,
                          hospitalName: hospitalLabel,
                          destinationUrl,
                        })
                      }
                    >
                      Hospital Channeling Page
                      <ExternalLink className="size-3" aria-hidden="true" />
                    </Button>
                  ) : null}
                </div>

                {aff.schedules.length > 0 ? (
                  <ul className="mt-2.5 space-y-2">
                    {aff.schedules.map((sched) => {
                      const feeText = formatFeeRange(
                        sched.feeMinLkr,
                        sched.feeMaxLkr,
                      )
                      const updatedText = formatUpdatedAgo(
                        sched.lastObservedAt,
                        now,
                      )
                      const isStale = sched.freshness === 'stale'

                      return (
                        <li
                          key={sched.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-background px-3 py-2 text-xs ring-1 ring-border/60"
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <CalendarClock
                              className="size-3.5 text-primary"
                              aria-hidden="true"
                            />
                            <span className="font-medium text-foreground">
                              {formatDayOfWeek(sched.dayOfWeek)}
                            </span>
                            <span className="text-muted-foreground">
                              {formatTimeRange(sched.startTime, sched.endTime)}
                            </span>
                            {feeText ? (
                              <span className="rounded bg-muted px-1.5 py-0.5 text-[11px] font-medium text-foreground">
                                {feeText}
                              </span>
                            ) : null}
                          </div>

                          <div className="flex items-center gap-2">
                            <span className="text-[11px] text-muted-foreground">
                              {updatedText}
                            </span>
                            {isStale ? (
                              <Badge
                                variant="outline"
                                className="gap-1 border-amber-400 bg-amber-50 px-1.5 py-0 text-[11px] text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200"
                              >
                                <AlertTriangle
                                  className="size-3"
                                  aria-hidden="true"
                                />
                                {sched.freshnessLabel ?? 'May be outdated'}
                              </Badge>
                            ) : null}
                          </div>
                        </li>
                      )
                    })}
                  </ul>
                ) : (
                  <p className="mt-2.5 flex items-center gap-1.5 rounded-lg bg-background px-3 py-2 text-xs text-muted-foreground ring-1 ring-border/60">
                    <AlertTriangle
                      className="size-3.5 shrink-0 text-amber-600"
                      aria-hidden="true"
                    />
                    <span>
                      {aff.scheduleNotice ??
                        'Check hospital for current schedule'}
                    </span>
                  </p>
                )}
              </div>
            )
          })
        )}
      </CardContent>

      <CardFooter className="flex items-center justify-between border-t border-border/60 pt-3">
        <span className="text-[11px] text-muted-foreground">
          Published schedules only — not live slot availability
        </span>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="gap-1.5 text-xs"
          onClick={() => onSelectDoctor(doctor)}
        >
          <UserRound className="size-3.5" aria-hidden="true" />
          View Profile
        </Button>
      </CardFooter>
    </Card>
  )
}
