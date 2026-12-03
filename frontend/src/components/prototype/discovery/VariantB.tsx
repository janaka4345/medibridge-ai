import { useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ExternalLink,
  MapPin,
  PhoneCall,
  Plus,
  Send,
  ShieldAlert,
  ShieldCheck,
  X,
} from 'lucide-react'
import type { DiscoveryVariantProps } from './types'

/**
 * Variant B — Plain-English Split Consultation Workspace
 * Conversation on the left; editable health summary, specialty filter, and doctor shortlist on the right.
 */
export function DiscoveryVariantB({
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
    <div className="flex min-h-dvh flex-col bg-slate-100 pb-20 text-slate-900">
      {/* Compact top bar */}
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-5 py-2.5">
        <div className="flex items-center gap-3">
          <span className="text-sm font-bold tracking-tight text-slate-900">
            MediBridge AI
          </span>
          <span className="h-4 w-px bg-slate-200" />
          <span className="text-xs text-slate-500">
            Find a Doctor &amp; Clinic Schedules · Sri Lanka
          </span>
        </div>

        <div className="flex items-center gap-3 text-xs">
          <span className="hidden text-slate-500 md:inline">
            Information guide only · Emergencies: <strong className="text-red-700">1990</strong>
          </span>
          {isGuest && (
            <span className="rounded-md bg-slate-100 px-2 py-1 font-medium text-slate-700">
              Guest visit · Clears after 24 hours
            </span>
          )}
        </div>
      </header>

      {/* Split 2-pane body */}
      <div className="grid flex-1 grid-cols-1 lg:grid-cols-12">
        {/* LEFT PANE: Conversation */}
        <section className="flex flex-col border-r border-slate-200 bg-white lg:col-span-5">
          <div className="border-b border-slate-100 px-5 py-3">
            <h2 className="text-xs font-semibold text-slate-700">
              Your Conversation
            </h2>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {!consented ? (
              <div className="rounded-xl border border-teal-300 bg-teal-50/50 p-4">
                <div className="flex items-center gap-2 text-sm font-semibold text-teal-950">
                  <ShieldCheck className="size-4 text-teal-700" />
                  Before we begin
                </div>
                <p className="mt-2 text-xs leading-relaxed text-teal-900">
                  MediBridge AI helps you find the right type of doctor and check hospital clinic
                  times. It does not diagnose medical conditions or book appointments. Guest
                  conversations are automatically deleted after 24 hours.
                </p>
                <button
                  type="button"
                  onClick={onAcceptConsent}
                  className="mt-3 w-full rounded-lg bg-teal-700 px-3 py-2 text-xs font-semibold text-white hover:bg-teal-800"
                >
                  I understand, continue
                </button>
              </div>
            ) : (
              messages.map((msg) => (
                <div key={msg.id} className="space-y-1">
                  <div className="flex items-center justify-between text-[11px] text-slate-400">
                    <span className="font-medium text-slate-600">
                      {msg.role === 'patient' ? 'You' : 'MediBridge Assistant'}
                    </span>
                    <span>{msg.timestamp}</span>
                  </div>
                  <div
                    className={`rounded-xl px-3.5 py-2.5 text-sm leading-relaxed ${
                      msg.role === 'patient'
                        ? 'bg-slate-900 text-white'
                        : 'border border-slate-200 bg-slate-50 text-slate-800'
                    }`}
                  >
                    {msg.text}
                  </div>
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault()
              onSendMessage()
            }}
            className="border-t border-slate-200 bg-slate-50 p-3"
          >
            <div className="flex gap-2">
              <input
                disabled={!consented || scenario === 'emergency'}
                value={draftMessage}
                onChange={(e) => onDraftChange(e.target.value)}
                placeholder={
                  !consented
                    ? 'Confirm the notice above to start…'
                    : scenario === 'emergency'
                      ? 'Chat paused while urgent care notice is shown'
                      : 'Describe your symptoms or ask a follow-up…'
                }
                className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100"
              />
              <button
                type="submit"
                disabled={!consented || scenario === 'emergency'}
                className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3.5 py-2 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-40"
              >
                <Send className="size-4" />
                Send
              </button>
            </div>
          </form>
        </section>

        {/* RIGHT PANE: Health Summary & Doctor Shortlist */}
        <section
          className={`flex flex-col gap-5 overflow-y-auto p-5 lg:col-span-7 ${
            !consented ? 'pointer-events-none opacity-45' : ''
          }`}
        >
          {scenario === 'emergency' ? (
            <div className="flex flex-1 flex-col justify-center rounded-2xl border-2 border-red-600 bg-white p-8 shadow-sm">
              <div className="inline-flex w-fit items-center gap-2 rounded-full bg-red-100 px-3 py-1 text-xs font-semibold text-red-800">
                <ShieldAlert className="size-4" />
                Urgent Safety Notice
              </div>
              <h2 className="mt-3 text-2xl font-bold text-red-950">
                Seek emergency medical care right away
              </h2>
              <p className="mt-2 max-w-xl text-sm leading-relaxed text-red-900">
                {emergencyReason ??
                  'Based on what you described, please do not wait for a routine clinic appointment. Contact emergency medical services immediately.'}
              </p>

              <div className="mt-6 flex flex-wrap gap-3">
                <a
                  href="tel:1990"
                  className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-5 py-3 text-sm font-semibold text-white hover:bg-red-700"
                >
                  <PhoneCall className="size-4" />
                  Call 1990 Suwa Seriya Ambulance
                </a>
                <div className="inline-flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-5 py-3 text-sm font-medium text-red-900">
                  <MapPin className="size-4" />
                  Go to the nearest hospital Emergency Unit (ETU)
                </div>
              </div>

              <div className="mt-6 border-t border-slate-200 pt-4">
                <button
                  type="button"
                  onClick={onClarifyNonEmergency}
                  className="text-xs font-medium text-slate-600 underline hover:text-slate-900"
                >
                  I typed this by mistake or it is not happening now — update my health summary
                </button>
              </div>
            </div>
          ) : (
            <>
              {/* Editable Health Summary */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Your Health Summary
                  </h3>
                  <span className="text-[11px] text-slate-500">
                    Edit anytime · Suggestions update automatically
                  </span>
                </div>

                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {intake.symptoms.map((sym) => (
                    <span
                      key={sym}
                      className="inline-flex items-center gap-1 rounded-md border border-teal-200 bg-teal-50 px-2.5 py-1 text-xs font-medium text-teal-900"
                    >
                      {sym}
                      <button
                        type="button"
                        aria-label={`Remove ${sym}`}
                        onClick={() =>
                          onUpdateIntake({
                            ...intake,
                            symptoms: intake.symptoms.filter((s) => s !== sym),
                          })
                        }
                        className="text-teal-700 hover:text-red-600"
                      >
                        <X className="size-3" />
                      </button>
                    </span>
                  ))}

                  <div className="inline-flex items-center gap-1">
                    <input
                      value={newSymptom}
                      onChange={(e) => setNewSymptom(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          addSymptom()
                        }
                      }}
                      placeholder="Add symptom…"
                      className="w-36 rounded-md border border-slate-300 px-2 py-1 text-xs"
                    />
                    <button
                      type="button"
                      onClick={addSymptom}
                      className="inline-flex size-6 items-center justify-center rounded-md bg-slate-800 text-white hover:bg-slate-700"
                      aria-label="Add symptom"
                    >
                      <Plus className="size-3.5" />
                    </button>
                  </div>
                </div>

                <div className="mt-3 grid grid-cols-3 gap-3 border-t border-slate-100 pt-3 text-xs">
                  <label className="block">
                    <span className="text-slate-500">How long</span>
                    <input
                      value={intake.duration}
                      onChange={(e) =>
                        onUpdateIntake({ ...intake, duration: e.target.value })
                      }
                      className="mt-1 w-full rounded-md border border-slate-200 px-2 py-1 text-slate-800"
                    />
                  </label>
                  <label className="block">
                    <span className="text-slate-500">Age group</span>
                    <select
                      value={intake.ageBand}
                      onChange={(e) =>
                        onUpdateIntake({
                          ...intake,
                          ageBand: e.target.value as typeof intake.ageBand,
                        })
                      }
                      className="mt-1 w-full rounded-md border border-slate-200 px-2 py-1 text-slate-800"
                    >
                      <option value="child">Child</option>
                      <option value="adult">Adult</option>
                      <option value="older_adult">Older adult (65+)</option>
                    </select>
                  </label>
                  <label className="block">
                    <span className="text-slate-500">District</span>
                    <select
                      value={intake.district}
                      onChange={(e) =>
                        onUpdateIntake({ ...intake, district: e.target.value })
                      }
                      className="mt-1 w-full rounded-md border border-slate-200 px-2 py-1 text-slate-800"
                    >
                      <option value="Colombo">Colombo</option>
                      <option value="Gampaha">Gampaha</option>
                      <option value="Kandy">Kandy</option>
                    </select>
                  </label>
                </div>
              </div>

              {scenario === 'degraded' && (
                <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-900">
                  <strong>Chat is temporarily unavailable.</strong> You can still browse doctors
                  and hospital clinic schedules by specialty below.
                </div>
              )}

              {/* Specialty Filter Strip */}
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => onSelectSpecialty(null)}
                  className={`rounded-full px-3 py-1.5 text-xs font-medium ${
                    selectedSpecialtyId === null
                      ? 'bg-slate-900 text-white'
                      : 'border border-slate-200 bg-white text-slate-700'
                  }`}
                >
                  All suggested specialties ({doctors.length})
                </button>
                {specialties.map((spec) => (
                  <button
                    key={spec.id}
                    type="button"
                    onClick={() =>
                      onSelectSpecialty(
                        selectedSpecialtyId === spec.id ? null : spec.id,
                      )
                    }
                    className={`rounded-full px-3 py-1.5 text-xs font-medium ${
                      selectedSpecialtyId === spec.id
                        ? 'bg-teal-700 text-white'
                        : 'border border-slate-200 bg-white text-slate-700 hover:border-teal-400'
                    }`}
                  >
                    {spec.confidence === 'fallback'
                      ? 'General Physician (Safe first stop)'
                      : spec.name}
                  </button>
                ))}
              </div>

              {/* Doctor Cards Grid */}
              <div className="grid gap-3 md:grid-cols-2">
                {visibleDoctors.map((doc) => (
                  <article
                    key={doc.id}
                    className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h4 className="text-sm font-semibold text-slate-900">
                            {doc.fullName}
                          </h4>
                          <p className="text-xs text-slate-500">
                            {doc.specialtyName} · {doc.distanceKm} km away
                          </p>
                        </div>
                        {doc.verificationStatus === 'unverified_sourced' ? (
                          <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                            Not yet verified
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                            <CheckCircle2 className="size-3" />
                            Verified ({doc.slmcNumber})
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {doc.qualifications}
                      </p>

                      <div className="mt-3 space-y-2">
                        {doc.schedules.map((sched, i) => (
                          <div
                            key={i}
                            className="rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs"
                          >
                            <p className="font-medium text-slate-800">
                              {sched.hospitalName}
                            </p>
                            <p className="mt-0.5 text-slate-600">
                              {sched.days} ({sched.timeWindow})
                            </p>
                            <div className="mt-1.5 flex items-center justify-between gap-2">
                              <span
                                className={`inline-flex items-center gap-1 text-[10px] ${
                                  sched.isStale
                                    ? 'font-semibold text-amber-700'
                                    : 'text-slate-500'
                                }`}
                              >
                                <Clock className="size-3" />
                                {sched.isStale
                                  ? `May be outdated (checked ${sched.observedDaysAgo} days ago)`
                                  : `Checked ${sched.observedDaysAgo} days ago`}
                              </span>
                              <button
                                type="button"
                                onClick={() => onOpenRedirect(doc.fullName, sched)}
                                className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-700 hover:underline"
                              >
                                Book on hospital site
                                <ExternalLink className="size-3" />
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>

                    {doc.verificationStatus === 'unverified_sourced' && (
                      <p className="mt-3 flex items-center gap-1.5 rounded-md bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-900">
                        <AlertTriangle className="size-3.5 shrink-0" />
                        Listed from the hospital website; SLMC registration has not been verified yet.
                      </p>
                    )}
                  </article>
                ))}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  )
}
