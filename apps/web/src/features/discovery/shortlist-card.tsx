import {
  AlertTriangle,
  Bookmark,
  BookmarkCheck,
  Clock,
  ExternalLink,
} from 'lucide-react'

import type { ShortlistDoctorPayload } from './types'
import { Button } from '@/components/ui/button'
import {
  formatDayOfWeek,
  formatFeeRange,
  formatTimeRange,
  formatUpdatedAgo,
} from '@/features/directory/formatters'
import type { ExternalRedirectTarget } from '@/features/directory/types'
import { VerificationBadge } from '@/features/directory/verification-badge'

interface ShortlistCardProps {
  doctor: ShortlistDoctorPayload
  canSave: boolean
  isSaved: boolean
  isSaving: boolean
  onToggleSave: (doctorId: string, currentlySaved: boolean) => void
  onOpenRedirect: (target: ExternalRedirectTarget) => void
}

export function ShortlistCard({
  doctor,
  canSave,
  isSaved,
  isSaving,
  onToggleSave,
  onOpenRedirect,
}: ShortlistCardProps) {
  return (
    <article
      data-testid="discovery-doctor-card"
      className="flex flex-col justify-between rounded-xl border border-border bg-card p-4 shadow-xs"
    >
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <h4 className="text-sm font-semibold text-foreground">
              {doctor.canonical_name}
            </h4>
            <p className="text-xs text-muted-foreground">
              {doctor.title || 'Medical Practitioner'}
              {doctor.nearest_distance_km !== null
                ? ` · ${doctor.nearest_distance_km.toFixed(1)} km away`
                : ''}
            </p>
          </div>

          <div className="flex shrink-0 items-center gap-1.5">
            <VerificationBadge
              status={doctor.verification_status}
              label={doctor.verification_badge_label}
            />
            {canSave ? (
              <Button
                type="button"
                variant="ghost"
                size="icon-xs"
                disabled={isSaving}
                aria-label={
                  isSaved
                    ? `Remove ${doctor.canonical_name} from saved doctors`
                    : `Save ${doctor.canonical_name}`
                }
                onClick={() => onToggleSave(doctor.doctor_id, isSaved)}
              >
                {isSaved ? (
                  <BookmarkCheck
                    className="size-4 text-primary"
                    aria-hidden="true"
                  />
                ) : (
                  <Bookmark
                    className="size-4 text-muted-foreground"
                    aria-hidden="true"
                  />
                )}
              </Button>
            ) : null}
          </div>
        </div>

        {doctor.qualifications_text ? (
          <p className="mt-1 text-[11px] text-muted-foreground">
            {doctor.qualifications_text}
          </p>
        ) : null}

        <div className="mt-3 space-y-2">
          {doctor.affiliations.map((aff) => {
            const hospitalLabel = aff.branch_name
              ? `${aff.hospital_name} (${aff.branch_name})`
              : aff.hospital_name

            return (
              <div
                key={aff.hospital_id}
                className="rounded-lg border border-border/70 bg-muted/35 p-2.5 text-xs"
              >
                <div className="flex items-baseline justify-between gap-2">
                  <p className="font-medium text-foreground">{hospitalLabel}</p>
                  {aff.district ? (
                    <span className="shrink-0 text-[10px] text-muted-foreground">
                      {aff.city ? `${aff.city}, ` : ''}
                      {aff.district}
                    </span>
                  ) : null}
                </div>

                {aff.schedules.length > 0 ? (
                  <div className="mt-1.5 space-y-1.5">
                    {aff.schedules.map((sched) => {
                      const fee = formatFeeRange(
                        sched.fee_min_lkr,
                        sched.fee_max_lkr,
                      )
                      const destination =
                        sched.booking_url ||
                        aff.booking_url ||
                        sched.source_url ||
                        ''

                      return (
                        <div
                          key={sched.schedule_id}
                          className="border-t border-border/50 pt-1.5 first:border-t-0 first:pt-0"
                        >
                          <p className="text-foreground/90">
                            {formatDayOfWeek(sched.day_of_week)} ·{' '}
                            {formatTimeRange(sched.start_time, sched.end_time)}
                            {fee ? ` · ${fee}` : ''}
                          </p>
                          <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
                            <span
                              className={`inline-flex items-center gap-1 text-[10px] ${
                                sched.is_stale
                                  ? 'font-semibold text-amber-700 dark:text-amber-300'
                                  : 'text-muted-foreground'
                              }`}
                            >
                              <Clock className="size-3" aria-hidden="true" />
                              {sched.is_stale
                                ? `May be outdated (${formatUpdatedAgo(sched.last_observed_at)})`
                                : formatUpdatedAgo(sched.last_observed_at)}
                            </span>

                            {destination ? (
                              <button
                                type="button"
                                onClick={() =>
                                  onOpenRedirect({
                                    doctorName: doctor.canonical_name,
                                    hospitalName: hospitalLabel,
                                    destinationUrl: destination,
                                  })
                                }
                                className="inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                              >
                                Book on hospital site
                                <ExternalLink
                                  className="size-3"
                                  aria-hidden="true"
                                />
                              </button>
                            ) : (
                              <span className="text-[11px] text-muted-foreground">
                                Contact hospital to book
                              </span>
                            )}
                          </div>
                        </div>
                      )
                    })}
                  </div>
                ) : (
                  <div className="mt-1.5 flex items-center justify-between gap-2">
                    <span className="text-[11px] text-muted-foreground">
                      {aff.schedule_notice ||
                        'Contact hospital for current clinic times'}
                    </span>
                    {aff.booking_url ? (
                      <button
                        type="button"
                        onClick={() =>
                          onOpenRedirect({
                            doctorName: doctor.canonical_name,
                            hospitalName: hospitalLabel,
                            destinationUrl: aff.booking_url ?? '',
                          })
                        }
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                      >
                        Book on hospital site
                        <ExternalLink className="size-3" aria-hidden="true" />
                      </button>
                    ) : null}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {doctor.verification_status === 'unverified_sourced' ? (
        <p className="mt-3 flex items-center gap-1.5 rounded-md bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
          <AlertTriangle className="size-3.5 shrink-0" aria-hidden="true" />
          Listed from a public hospital directory; SLMC registration has not
          been verified yet.
        </p>
      ) : null}
    </article>
  )
}
