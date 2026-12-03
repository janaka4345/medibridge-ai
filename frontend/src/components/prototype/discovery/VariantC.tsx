import { useState } from 'react'
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Clock,
  ExternalLink,
  MessageSquare,
  PhoneCall,
  Send,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react'
import { CONSENT_VERSION } from '../mock-data'
import type { DiscoveryVariantProps } from './types'

/**
 * Variant C — Guided Step Rail + Dense Directory
 * Left vertical journey rail (Consent -> Health Context -> Specialty -> Shortlist),
 * compact collapsible chat panel, high-density aligned table for comparing Verified Profiles
 * & Published Schedules, and a full-screen high-contrast Emergency Takeover modal.
 */
export function DiscoveryVariantC({
  scenario,
  consented,
  isGuest,
  intake,
  messages,
  selectedSpecialtyId,
  specialties,
  doctors,
  emergencyReason,
  draftMessage,
  onAcceptConsent,
  onUpdateIntake,
  onSelectSpecialty,
  onDraftChange,
  onSendMessage,
  onClarifyNonEmergency,
  onOpenRedirect,
}: DiscoveryVariantProps) {
  const [chatOpen, setChatOpen] = useState(true)

  const visibleDoctors = selectedSpecialtyId
    ? doctors.filter((d) => d.specialtyId === selectedSpecialtyId)
    : doctors

  const steps = [
    { id: 1, label: 'Consent Record', done: consented },
    { id: 2, label: 'Health Context', done: consented && intake.symptoms.length > 0 },
    {
      id: 3,
      label: 'Specialty Navigation',
      done: consented && (scenario === 'shortlist' || scenario === 'degraded'),
    },
    {
      id: 4,
      label: 'Published Schedules',
      done: consented && (scenario === 'shortlist' || scenario === 'degraded'),
    },
  ]

  return (
    <div className="relative flex min-h-dvh bg-[#FAFAFA] pb-20 text-neutral-900">
      {/* FULL-SCREEN EMERGENCY TAKEOVER MODAL */}
      {scenario === 'emergency' && (
        <div
          role="alertdialog"
          aria-modal="true"
          className="fixed inset-0 z-40 flex items-center justify-center bg-red-950/95 p-6 text-white"
        >
          <div className="max-w-lg space-y-5 rounded-2xl border border-red-400/40 bg-red-900/90 p-7 shadow-2xl">
            <div className="flex items-center gap-3">
              <div className="flex size-12 items-center justify-center rounded-full bg-white text-red-700">
                <ShieldAlert className="size-6" />
              </div>
              <div>
                <p className="text-xs font-medium text-red-200">
                  Safety Gate · Emergency Stop
                </p>
                <h2 className="text-xl font-bold">
                  Do not wait for a channeling appointment
                </h2>
              </div>
            </div>

            <p className="text-sm leading-relaxed text-red-100">
              {emergencyReason ??
                'Your description includes symptoms that may require immediate emergency medical attention.'}
            </p>

            <div className="space-y-2.5">
              <a
                href="tel:1990"
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-white px-5 py-3.5 text-base font-bold text-red-800 hover:bg-red-50"
              >
                <PhoneCall className="size-5" />
                Call 1990 Suwa Seriya Ambulance
              </a>
              <p className="text-center text-xs text-red-200">
                Or go directly to the nearest hospital Emergency Treatment Unit (ETU).
              </p>
            </div>

            <div className="border-t border-red-700 pt-4 text-center">
              <button
                type="button"
                onClick={onClarifyNonEmergency}
                className="rounded-lg border border-red-400/60 px-4 py-2 text-xs font-medium text-red-100 hover:bg-red-800"
              >
                I typed this by mistake / clarify symptom details
              </button>
            </div>
          </div>
        </div>
      )}

      {/* LEFT VERTICAL STEP RAIL */}
      <aside className="hidden w-64 shrink-0 flex-col justify-between border-r border-neutral-200 bg-white p-5 md:flex">
        <div>
          <div className="mb-6">
            <h1 className="text-base font-bold tracking-tight text-neutral-900">
              MediBridge AI
            </h1>
            <p className="text-xs text-neutral-500">
              Guided Doctor Discovery
            </p>
          </div>

          <ol className="space-y-4">
            {steps.map((step) => (
              <li key={step.id} className="flex items-start gap-3">
                <span
                  className={`mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
                    step.done
                      ? 'bg-emerald-600 text-white'
                      : 'border border-neutral-300 bg-neutral-50 text-neutral-500'
                  }`}
                >
                  {step.done ? <Check className="size-3.5" /> : step.id}
                </span>
                <div>
                  <p className="text-xs font-semibold text-neutral-800">
                    {step.label}
                  </p>
                  <p className="text-[11px] text-neutral-500">
                    {step.done ? 'Completed' : 'Pending'}
                  </p>
                </div>
              </li>
            ))}
          </ol>

          <div className="mt-8 rounded-xl border border-neutral-200 bg-neutral-50 p-3 text-xs">
            <p className="font-semibold text-neutral-800">Structured Intake</p>
            <p className="mt-1 text-neutral-600">
              {intake.symptoms.join(', ') || 'No symptoms entered'}
            </p>
            <p className="mt-1 text-neutral-500">
              {intake.duration} · {intake.district}
            </p>
          </div>
        </div>

        <div className="space-y-2 border-t border-neutral-200 pt-4 text-[11px] text-neutral-500">
          <p className="flex items-center gap-1.5 font-medium text-neutral-700">
            <ShieldCheck className="size-3.5 text-emerald-700" />
            Non-diagnostic platform
          </p>
          <p>{isGuest ? 'Guest Session (24h auto-purge)' : 'Signed-in Patient'}</p>
          <p>Emergencies: call 1990</p>
        </div>
      </aside>

      {/* MAIN CONTENT AREA */}
      <main className="flex-1 overflow-y-auto p-6">
        <div className="mx-auto max-w-5xl space-y-6">
          {/* Consent blocker */}
          {!consented ? (
            <div className="rounded-xl border border-neutral-300 bg-white p-6">
              <h2 className="text-lg font-semibold">
                Acknowledge non-diagnostic scope ({CONSENT_VERSION})
              </h2>
              <p className="mt-2 max-w-2xl text-sm text-neutral-600">
                MediBridge AI helps you navigate specialties and review hospital Published
                Schedules. It does not diagnose medical conditions or reserve live appointments.
              </p>
              <button
                type="button"
                onClick={onAcceptConsent}
                className="mt-4 rounded-lg bg-neutral-900 px-4 py-2 text-sm font-medium text-white hover:bg-neutral-800"
              >
                Agree and continue
              </button>
            </div>
          ) : (
            <>
              {/* Compact Collapsible Chat Drawer */}
              <section className="rounded-xl border border-neutral-200 bg-white">
                <div className="flex items-center justify-between border-b border-neutral-100 px-4 py-3">
                  <div className="flex items-center gap-2">
                    <MessageSquare className="size-4 text-neutral-600" />
                    <h2 className="text-sm font-semibold">
                      Discovery Conversation ({messages.length} turns)
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => setChatOpen((o) => !o)}
                    className="text-xs font-medium text-neutral-600 hover:text-neutral-900"
                  >
                    {chatOpen ? 'Collapse chat' : 'Expand chat'}
                  </button>
                </div>

                {chatOpen && (
                  <div className="space-y-3 p-4">
                    <div className="max-h-44 space-y-2 overflow-y-auto pr-1">
                      {messages.map((m) => (
                        <div key={m.id} className="text-xs">
                          <span className="font-semibold text-neutral-900">
                            {m.role === 'patient' ? 'You: ' : 'MediBridge: '}
                          </span>
                          <span className="text-neutral-700">{m.text}</span>
                        </div>
                      ))}
                    </div>

                    <form
                      onSubmit={(e) => {
                        e.preventDefault()
                        onSendMessage()
                      }}
                      className="flex gap-2 border-t border-neutral-100 pt-3"
                    >
                      <input
                        value={draftMessage}
                        onChange={(e) => onDraftChange(e.target.value)}
                        placeholder='Refine your symptoms or ask a follow-up (try "chest pain")…'
                        className="flex-1 rounded-lg border border-neutral-300 px-3 py-1.5 text-xs"
                      />
                      <button
                        type="submit"
                        className="inline-flex items-center gap-1 rounded-lg bg-neutral-900 px-3 py-1.5 text-xs font-medium text-white"
                      >
                        <Send className="size-3.5" />
                        Update
                      </button>
                    </form>
                  </div>
                )}
              </section>

              {/* Inline quick filter + Specialty chips */}
              <section className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => onSelectSpecialty(null)}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                      selectedSpecialtyId === null
                        ? 'bg-neutral-900 text-white'
                        : 'border border-neutral-300 bg-white text-neutral-700'
                    }`}
                  >
                    All ({doctors.length})
                  </button>
                  {specialties.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() =>
                        onSelectSpecialty(selectedSpecialtyId === s.id ? null : s.id)
                      }
                      className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                        selectedSpecialtyId === s.id
                          ? 'bg-emerald-700 text-white'
                          : 'border border-neutral-300 bg-white text-neutral-700'
                      }`}
                    >
                      {s.name}
                    </button>
                  ))}
                </div>

                <div className="flex items-center gap-2 text-xs">
                  <span className="text-neutral-500">District:</span>
                  <select
                    value={intake.district}
                    onChange={(e) =>
                      onUpdateIntake({ ...intake, district: e.target.value })
                    }
                    className="rounded-md border border-neutral-300 bg-white px-2 py-1 text-xs"
                  >
                    <option value="Colombo">Colombo</option>
                    <option value="Gampaha">Gampaha</option>
                    <option value="Kandy">Kandy</option>
                  </select>
                </div>
              </section>

              {/* Dense Scannable Doctor Comparison Table */}
              <section className="overflow-hidden rounded-xl border border-neutral-200 bg-white">
                <table className="w-full border-collapse text-left text-xs">
                  <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-600">
                    <tr>
                      <th className="px-4 py-3 font-semibold">Doctor &amp; Specialty</th>
                      <th className="px-4 py-3 font-semibold">Profile Status</th>
                      <th className="px-4 py-3 font-semibold">Hospital &amp; Published Schedule</th>
                      <th className="px-4 py-3 font-semibold">Freshness</th>
                      <th className="px-4 py-3 text-right font-semibold">Booking</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-100">
                    {visibleDoctors.flatMap((doc) =>
                      doc.schedules.map((sched, idx) => (
                        <tr key={`${doc.id}-${idx}`} className="hover:bg-neutral-50/80">
                          <td className="px-4 py-3">
                            <p className="font-semibold text-neutral-900">{doc.fullName}</p>
                            <p className="text-[11px] text-neutral-500">
                              {doc.specialtyName} · {doc.qualifications}
                            </p>
                          </td>
                          <td className="px-4 py-3">
                            {doc.verificationStatus === 'unverified_sourced' ? (
                              <span className="inline-flex items-center gap-1 rounded bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                                <AlertTriangle className="size-3" />
                                Unverified Sourced
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800">
                                <CheckCircle2 className="size-3" />
                                {doc.slmcNumber}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <p className="font-medium text-neutral-800">{sched.hospitalName}</p>
                            <p className="text-[11px] text-neutral-600">
                              {sched.days} · {sched.timeWindow}
                              {sched.feeLkr ? ` · ${sched.feeLkr}` : ''}
                            </p>
                          </td>
                          <td className="px-4 py-3">
                            <span
                              className={`inline-flex items-center gap-1 text-[11px] ${
                                sched.isStale
                                  ? 'font-semibold text-amber-700'
                                  : 'text-neutral-600'
                              }`}
                            >
                              <Clock className="size-3" />
                              {sched.isStale
                                ? `Stale (${sched.observedDaysAgo}d)`
                                : `${sched.observedDaysAgo}d ago`}
                            </span>
                            <p className="text-[10px] text-neutral-400">{sched.sourceName}</p>
                          </td>
                          <td className="px-4 py-3 text-right">
                            <button
                              type="button"
                              onClick={() => onOpenRedirect(doc.fullName, sched)}
                              className="inline-flex items-center gap-1 rounded-md border border-neutral-300 bg-white px-2.5 py-1.5 text-[11px] font-medium text-neutral-900 hover:border-neutral-900"
                            >
                              External site
                              <ExternalLink className="size-3" />
                            </button>
                          </td>
                        </tr>
                      )),
                    )}
                  </tbody>
                </table>
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  )
}
