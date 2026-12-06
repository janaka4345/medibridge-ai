import { MapPin, PhoneCall, ShieldAlert } from 'lucide-react'

import type { SafetyCardPayload } from './types'

interface EmergencyTakeoverProps {
  safety: SafetyCardPayload
  onClarifyNonEmergency: () => void
}

function shouldShowMentalHealthHotline(safety: SafetyCardPayload): boolean {
  if (safety.hotline === '1926') {
    return true
  }
  if (safety.escalation_copy && safety.escalation_copy.includes('1926')) {
    return true
  }
  return safety.matched_rule_ids.some((id) =>
    /self[_-]?harm|suicide|mental/i.test(id),
  )
}

export function EmergencyTakeover({
  safety,
  onClarifyNonEmergency,
}: EmergencyTakeoverProps) {
  const show1926 = shouldShowMentalHealthHotline(safety)
  const reasonText =
    safety.escalation_copy?.trim() ||
    'Based on what you described, please do not wait for a routine clinic appointment. Contact emergency medical services immediately.'

  return (
    <section
      role="alert"
      aria-label="Urgent Safety Notice"
      data-testid="emergency-takeover"
      className="flex flex-1 flex-col justify-center rounded-2xl border-2 border-red-600 bg-white p-6 shadow-sm sm:p-8 dark:border-red-500 dark:bg-card"
    >
      <div className="inline-flex w-fit items-center gap-2 rounded-full bg-red-100 px-3 py-1 text-xs font-semibold text-red-800 dark:bg-red-950/70 dark:text-red-200">
        <ShieldAlert className="size-4" aria-hidden="true" />
        Urgent Safety Notice
      </div>

      <h2 className="mt-3 text-2xl font-bold tracking-tight text-red-950 dark:text-red-100">
        Seek emergency medical care right away
      </h2>

      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-red-900 dark:text-red-200">
        {reasonText}
      </p>

      <div className="mt-6 flex flex-wrap gap-3">
        <a
          href="tel:1990"
          className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-5 py-3 text-sm font-semibold text-white transition-colors hover:bg-red-700"
        >
          <PhoneCall className="size-4" aria-hidden="true" />
          Call 1990 Suwa Seriya Ambulance
        </a>

        {show1926 ? (
          <a
            href="tel:1926"
            className="inline-flex items-center gap-2 rounded-xl bg-red-800 px-5 py-3 text-sm font-semibold text-white transition-colors hover:bg-red-900"
          >
            <PhoneCall className="size-4" aria-hidden="true" />
            Call 1926 National Mental Health Helpline
          </a>
        ) : null}

        <div className="inline-flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-5 py-3 text-sm font-medium text-red-900 dark:border-red-900/70 dark:bg-red-950/40 dark:text-red-200">
          <MapPin className="size-4 shrink-0" aria-hidden="true" />
          Go to the nearest hospital Emergency Treatment Unit (ETU)
        </div>
      </div>

      <p className="mt-4 text-xs text-muted-foreground">
        Routine doctor suggestions are hidden while this urgent safety notice is
        active.
      </p>

      <div className="mt-6 border-t border-border pt-4">
        <button
          type="button"
          onClick={onClarifyNonEmergency}
          className="text-xs font-medium text-muted-foreground underline underline-offset-2 transition-colors hover:text-foreground"
        >
          I typed this by mistake or it is not happening now — update my health
          summary
        </button>
      </div>
    </section>
  )
}
