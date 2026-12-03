import { useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ExternalLink,
  MapPin,
  Pencil,
  PhoneCall,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  X,
} from 'lucide-react'
import { CONSENT_VERSION } from '../mock-data'
import type { DiscoveryVariantProps } from './types'

/**
 * Variant A — Focused Clinical Stream
 * Single-column reading measure (max-w-2xl), porcelain canvas, chronological inline cards.
 */
export function DiscoveryVariantA({
  scenario,
  consented,
  consentTimestamp,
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
  onTriggerEmergency,
  onClarifyNonEmergency,
  onOpenRedirect,
}: DiscoveryVariantProps) {
  const [editingIntake, setEditingIntake] = useState(false)
  const [newSymptom, setNewSymptom] = useState('')

  const visibleDoctors = selectedSpecialtyId
    ? doctors.filter((d) => d.specialtyId === selectedSpecialtyId)
    : doctors

  const addSymptom = () => {
    const trimmed = newSymptom.trim()
    if (!trimmed) return
    onUpdateIntake({
      ...intake,
      symptoms: [...intake.symptoms, trimmed],
    })
    setNewSymptom('')
  }

  return (
    <div className="min-h-dvh bg-[#F6F8F9] pb-24 text-[#0F2933]">
      {/* Calm top header */}
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-2xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="flex size-8 items-center justify-center rounded-lg bg-[#0D7A6F] text-white">
              <Stethoscope className="size-4" />
            </div>
            <div>
              <h1 className="text-sm font-semibold tracking-tight text-[#0F2933]">
                MediBridge AI
              </h1>
              <p className="text-xs text-slate-500">
                Doctor Discovery &amp; Channeling Guide · Sri Lanka
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            {isGuest && (
              <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-slate-600">
                Guest Session (24h TTL)
              </span>
            )}
            <span className="rounded-full bg-teal-50 px-2.5 py-1 font-medium text-[#0D7A6F]">
              Non-diagnostic
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-2xl space-y-5 px-4 pt-6">
        {/* Persistent boundary notice */}
        <div className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600">
          <ShieldCheck className="mt-0.5 size-4 shrink-0 text-[#0D7A6F]" />
          <p className="leading-relaxed">
            MediBridge AI helps you explore medical specialties and find{' '}
            <strong className="font-medium text-slate-800">Published Schedules</strong> in Sri
            Lanka. It does not diagnose conditions or prescribe treatment. For emergencies, call{' '}
            <strong className="font-semibold text-red-700">1990 Suwa Seriya</strong>.
          </p>
        </div>

        {/* Consent Record inline gate */}
        {!consented && (
          <section className="rounded-2xl border-2 border-[#0D7A6F]/30 bg-white p-5 shadow-sm">
            <h2 className="text-base font-semibold text-[#0F2933]">
              Before we begin your Doctor Discovery
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              Your messages are used only to suggest relevant specialties and nearby hospital
              channeling schedules. Guest sessions are automatically purged after 24 hours unless
              you sign in and choose to save them.
            </p>
            <ul className="mt-3 space-y-1.5 text-xs text-slate-600">
              <li>• Suggestions are non-diagnostic and always include a General Physician option.</li>
              <li>• Schedules are sourced from hospital directories and are not live booking slots.</li>
              <li>• Consent Record version: {CONSENT_VERSION}</li>
            </ul>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={onAcceptConsent}
                className="rounded-lg bg-[#0D7A6F] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#0A6259]"
              >
                I understand — start Doctor Discovery
              </button>
              <span className="text-xs text-slate-500">
                Required before health context is processed
              </span>
            </div>
          </section>
        )}

        {/* Emergency Safety Gate Takeover */}
        {scenario === 'emergency' && (
          <section
            role="alert"
            className="rounded-2xl border-2 border-red-600 bg-red-50 p-6 shadow-md"
          >
            <div className="flex items-start gap-3">
              <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-red-600 text-white">
                <ShieldAlert className="size-5" />
              </div>
              <div className="space-y-3">
                <div>
                  <h2 className="text-lg font-bold text-red-950">
                    Seek urgent emergency medical care now
                  </h2>
                  <p className="mt-1 text-sm text-red-900">
                    {emergencyReason ??
                      'Your message mentioned a potential emergency red flag. Do not wait for a routine channeling appointment.'}
                  </p>
                </div>

                <div className="grid gap-2.5 sm:grid-cols-2">
                  <a
                    href="tel:1990"
                    className="flex items-center justify-center gap-2 rounded-xl bg-red-700 px-4 py-3 text-sm font-semibold text-white hover:bg-red-800"
                  >
                    <PhoneCall className="size-4" />
                    Call 1990 (Suwa Seriya)
                  </a>
                  <div className="flex items-center justify-center gap-2 rounded-xl border border-red-300 bg-white px-4 py-3 text-sm font-medium text-red-900">
                    <MapPin className="size-4 text-red-600" />
                    Go to nearest hospital ETU
                  </div>
                </div>

                <div className="border-t border-red-200 pt-3">
                  <p className="text-xs text-red-800">
                    Entered this by mistake or describing a past resolved symptom?
                  </p>
                  <button
                    type="button"
                    onClick={onClarifyNonEmergency}
                    className="mt-2 rounded-lg border border-red-300 bg-white px-3 py-1.5 text-xs font-medium text-red-900 hover:bg-red-100"
                  >
                    Clarify symptom details &amp; re-check Safety Gate
                  </button>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* Conversation stream */}
        {consented && (
          <div className="space-y-4">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex ${msg.role === 'patient' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    msg.role === 'patient'
                      ? 'bg-[#0F2933] text-white'
                      : 'border border-slate-200 bg-white text-slate-800'
                  }`}
                >
                  <p>{msg.text}</p>
                  <span
                    className={`mt-1.5 block text-[11px] ${
                      msg.role === 'patient' ? 'text-slate-300' : 'text-slate-400'
                    }`}
                  >
                    {msg.timestamp}
                  </span>
                </div>
              </div>
            ))}

            {/* Inline Editable Structured Intake Card */}
            {scenario !== 'emergency' && (
              <section className="rounded-2xl border border-teal-200 bg-white p-4 shadow-xs">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Sparkles className="size-4 text-[#0D7A6F]" />
                    <h3 className="text-sm font-semibold text-[#0F2933]">
                      Structured Intake (Editable)
                    </h3>
                  </div>
                  <button
                    type="button"
                    onClick={() => setEditingIntake((v) => !v)}
                    className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-[#0D7A6F] hover:bg-teal-50"
                  >
                    <Pencil className="size-3.5" />
                    {editingIntake ? 'Done editing' : 'Edit details'}
                  </button>
                </div>

                <div className="mt-3 grid gap-3 text-xs sm:grid-cols-2">
                  <div className="sm:col-span-2">
                    <span className="text-slate-500">Reported symptoms</span>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {intake.symptoms.map((sym) => (
                        <span
                          key={sym}
                          className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 font-medium text-slate-800"
                        >
                          {sym}
                          {editingIntake && (
                            <button
                              type="button"
                              aria-label={`Remove ${sym}`}
                              onClick={() =>
                                onUpdateIntake({
                                  ...intake,
                                  symptoms: intake.symptoms.filter((s) => s !== sym),
                                })
                              }
                              className="text-slate-500 hover:text-red-600"
                            >
                              <X className="size-3" />
                            </button>
                          )}
                        </span>
                      ))}
                    </div>

                    {editingIntake && (
                      <div className="mt-2 flex gap-2">
                        <input
                          value={newSymptom}
                          onChange={(e) => setNewSymptom(e.target.value)}
                          placeholder='Add symptom (try "chest pain" to test Safety Gate)'
                          className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-[#0D7A6F] focus:outline-none"
                        />
                        <button
                          type="button"
                          onClick={addSymptom}
                          className="rounded-lg bg-[#0D7A6F] px-3 py-1.5 text-xs font-medium text-white"
                        >
                          Add
                        </button>
                      </div>
                    )}
                  </div>

                  <div>
                    <span className="text-slate-500">Duration</span>
                    {editingIntake ? (
                      <input
                        value={intake.duration}
                        onChange={(e) =>
                          onUpdateIntake({ ...intake, duration: e.target.value })
                        }
                        className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1 text-xs"
                      />
                    ) : (
                      <p className="mt-0.5 font-medium text-slate-800">{intake.duration}</p>
                    )}
                  </div>

                  <div>
                    <span className="text-slate-500">Preferred District</span>
                    {editingIntake ? (
                      <select
                        value={intake.district}
                        onChange={(e) =>
                          onUpdateIntake({ ...intake, district: e.target.value })
                        }
                        className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1 text-xs"
                      >
                        <option value="Colombo">Colombo</option>
                        <option value="Gampaha">Gampaha</option>
                        <option value="Kandy">Kandy</option>
                        <option value="Galle">Galle</option>
                      </select>
                    ) : (
                      <p className="mt-0.5 font-medium text-slate-800">{intake.district}</p>
                    )}
                  </div>
                </div>

                <p className="mt-3 text-[11px] text-slate-500">
                  Editing any field automatically re-runs the deterministic Safety Gate and updates
                  your shortlist.
                </p>
              </section>
            )}

            {/* Degraded fallback card */}
            {scenario === 'degraded' && (
              <section className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
                <div className="flex items-start gap-2.5">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-700" />
                  <div>
                    <h3 className="font-semibold">
                      Conversational assistant temporarily unavailable
                    </h3>
                    <p className="mt-1 text-xs text-amber-900">
                      You can still browse verified doctors and Published Schedules directly by
                      specialty and district below.
                    </p>
                  </div>
                </div>
              </section>
            )}

            {/* Specialty Navigation & Shortlist */}
            {(scenario === 'shortlist' || scenario === 'degraded') && (
              <>
                <section className="space-y-2.5">
                  <div className="flex items-baseline justify-between">
                    <h3 className="text-sm font-semibold text-[#0F2933]">
                      Specialty Navigation
                    </h3>
                    <span className="text-xs text-slate-500">
                      Non-diagnostic · Click to filter doctors
                    </span>
                  </div>

                  <div className="grid gap-2 sm:grid-cols-3">
                    {specialties.map((spec) => {
                      const active = selectedSpecialtyId === spec.id
                      return (
                        <button
                          key={spec.id}
                          type="button"
                          onClick={() =>
                            onSelectSpecialty(active ? null : spec.id)
                          }
                          className={`rounded-xl border p-3 text-left transition-colors ${
                            active
                              ? 'border-[#0D7A6F] bg-teal-50/70'
                              : 'border-slate-200 bg-white hover:border-slate-300'
                          }`}
                        >
                          <div className="flex items-center justify-between gap-1">
                            <span className="text-xs font-semibold text-[#0F2933]">
                              {spec.name}
                            </span>
                          </div>
                          <span className="mt-1 inline-block rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                            {spec.confidence === 'primary'
                              ? 'Primary suggestion'
                              : spec.confidence === 'fallback'
                                ? 'Safe fallback'
                                : 'Alternative'}
                          </span>
                          <p className="mt-1.5 text-[11px] leading-snug text-slate-600">
                            {spec.rationale}
                          </p>
                        </button>
                      )
                    })}
                  </div>
                </section>

                <section className="space-y-3">
                  <div className="flex items-baseline justify-between">
                    <h3 className="text-sm font-semibold text-[#0F2933]">
                      Doctor Shortlist ({visibleDoctors.length})
                    </h3>
                    <span className="text-xs text-slate-500">
                      Verified Profiles ranked first
                    </span>
                  </div>

                  {visibleDoctors.map((doc) => (
                    <article
                      key={doc.id}
                      className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <h4 className="text-base font-semibold text-[#0F2933]">
                            {doc.fullName}
                          </h4>
                          <p className="text-xs text-slate-500">
                            {doc.qualifications} · {doc.specialtyName}
                          </p>
                        </div>

                        {doc.verificationStatus === 'verified_specialist' && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-800">
                            <CheckCircle2 className="size-3.5" />
                            Verified Specialist ({doc.slmcNumber})
                          </span>
                        )}
                        {doc.verificationStatus === 'verified_general' && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-sky-50 px-2.5 py-1 text-xs font-medium text-sky-800">
                            <CheckCircle2 className="size-3.5" />
                            Verified General ({doc.slmcNumber})
                          </span>
                        )}
                        {doc.verificationStatus === 'unverified_sourced' && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800">
                            <AlertTriangle className="size-3.5" />
                            Unverified Sourced Profile
                          </span>
                        )}
                      </div>

                      <div className="mt-3 space-y-2 border-t border-slate-100 pt-3">
                        {doc.schedules.map((sched, idx) => (
                          <div
                            key={idx}
                            className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2.5 text-xs"
                          >
                            <div className="space-y-0.5">
                              <p className="font-medium text-slate-800">
                                {sched.hospitalName}
                              </p>
                              <p className="text-slate-600">
                                {sched.days} · {sched.timeWindow}
                                {sched.feeLkr ? ` · ${sched.feeLkr}` : ''}
                              </p>
                              <p
                                className={`inline-flex items-center gap-1 text-[11px] ${
                                  sched.isStale
                                    ? 'font-medium text-amber-700'
                                    : 'text-slate-500'
                                }`}
                              >
                                <Clock className="size-3" />
                                {sched.isStale
                                  ? `Stale schedule — observed ${sched.observedDaysAgo} days ago (${sched.sourceName})`
                                  : `Published Schedule observed ${sched.observedDaysAgo}d ago (${sched.sourceName})`}
                              </p>
                            </div>

                            <button
                              type="button"
                              onClick={() => onOpenRedirect(doc.fullName, sched)}
                              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-[#0F2933] hover:border-[#0D7A6F] hover:text-[#0D7A6F]"
                            >
                              Hospital booking info
                              <ExternalLink className="size-3.5" />
                            </button>
                          </div>
                        ))}
                      </div>
                    </article>
                  ))}
                </section>
              </>
            )}
          </div>
        )}

        {/* Composer */}
        {consented && scenario !== 'emergency' && (
          <form
            onSubmit={(e) => {
              e.preventDefault()
              onSendMessage()
            }}
            className="sticky bottom-16 rounded-2xl border border-slate-300 bg-white p-2 shadow-lg"
          >
            <div className="flex items-end gap-2">
              <textarea
                rows={2}
                value={draftMessage}
                onChange={(e) => onDraftChange(e.target.value)}
                placeholder='Describe symptoms or preference… (try typing "chest pain" to trigger Pass 1 Safety Gate)'
                className="flex-1 resize-none border-0 bg-transparent px-2 py-1.5 text-sm text-slate-800 placeholder:text-slate-400 focus:outline-none"
              />
              <button
                type="submit"
                className="inline-flex size-9 shrink-0 items-center justify-center rounded-xl bg-[#0D7A6F] text-white hover:bg-[#0A6259]"
                aria-label="Send message"
              >
                <Send className="size-4" />
              </button>
            </div>
            <div className="mt-1.5 flex items-center justify-between border-t border-slate-100 px-2 pt-1.5 text-[11px] text-slate-400">
              <span>Consent recorded {consentTimestamp ?? CONSENT_VERSION}</span>
              <button
                type="button"
                onClick={() =>
                  onTriggerEmergency(
                    'Simulated Pass 1 Safety Gate match: "chest pain with shortness of breath".',
                  )
                }
                className="text-red-600 hover:underline"
              >
                Simulate emergency red flag
              </button>
            </div>
          </form>
        )}
      </main>
    </div>
  )
}
