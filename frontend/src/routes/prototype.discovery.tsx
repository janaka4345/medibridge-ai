/**
 * THROWAWAY UI PROTOTYPE — Ticket: Prototype Patient Doctor Discovery chat flow and Admin review queue UX
 * Three structurally different variants of the Patient Doctor Discovery surface,
 * switchable via ?variant=A|B|C and the floating bottom bar.
 */
import { useState } from 'react'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { ExternalLink, X } from 'lucide-react'
import {
  PrototypeSwitcher,
  type VariantKey,
  type VariantOption,
} from '@/components/prototype/PrototypeSwitcher'
import {
  EMERGENCY_TRIGGER_TERMS,
  INITIAL_INTAKE,
  MOCK_DOCTORS,
  MOCK_SPECIALTIES,
  type DiscoveryScenario,
  type PublishedScheduleEntry,
  type StructuredIntakeState,
} from '@/components/prototype/mock-data'
import { DiscoveryVariantA } from '@/components/prototype/discovery/VariantA'
import { DiscoveryVariantB } from '@/components/prototype/discovery/VariantB'
import { DiscoveryVariantC } from '@/components/prototype/discovery/VariantC'
import type { ChatTurn } from '@/components/prototype/discovery/types'

const VARIANTS: VariantOption[] = [
  { key: 'A', name: 'Focused Clinical Stream' },
  { key: 'B', name: 'Split Consultation Workspace' },
  { key: 'C', name: 'Guided Rail + Dense Table' },
]

const SCENARIOS: { key: DiscoveryScenario; label: string }[] = [
  { key: 'consent', label: '1. Guest Consent Gate' },
  { key: 'intake', label: '2. Intake & Clarification' },
  { key: 'shortlist', label: '3. Specialty + Shortlist' },
  { key: 'emergency', label: '4. Emergency 1990 Gate' },
  { key: 'degraded', label: '5. Degraded Fallback' },
]

const INITIAL_MESSAGES: ChatTurn[] = [
  {
    id: 'm1',
    role: 'patient',
    text: 'I have had a dry cough for about 10 days with mild wheezing at night. Looking for a doctor in Colombo.',
    timestamp: '10:14 AM',
  },
  {
    id: 'm2',
    role: 'assistant',
    text: 'I have added your details to Your Health Summary on the right. Based on clinician-reviewed guidance (not a diagnosis), a Respiratory Medicine specialist is the main specialty to consider, with ENT as an alternative and a General Physician as a safe first stop. You can edit any detail anytime to update these suggestions.',
    timestamp: '10:14 AM',
  },
]

function normalizeVariant(raw: unknown): VariantKey {
  if (raw === 'A' || raw === 'B' || raw === 'C') return raw
  return 'A'
}

export const Route = createFileRoute('/prototype/discovery')({
  validateSearch: (search: Record<string, unknown>) => ({
    variant: normalizeVariant(search.variant),
  }),
  component: DiscoveryPrototypePage,
})

function hasEmergencyTerm(text: string): string | null {
  const lower = text.toLowerCase()
  for (const term of EMERGENCY_TRIGGER_TERMS) {
    if (lower.includes(term)) {
      return `Your description mentions "${term}", which can be a sign of a medical emergency.`
    }
  }
  return null
}

function DiscoveryPrototypePage() {
  const { variant } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })

  const [scenario, setScenario] = useState<DiscoveryScenario>('shortlist')
  const [consented, setConsented] = useState(true)
  const [consentTimestamp, setConsentTimestamp] = useState<string | null>(
    '2026-12-02 10:13 IST',
  )
  const [intake, setIntake] = useState<StructuredIntakeState>(INITIAL_INTAKE)
  const [messages, setMessages] = useState<ChatTurn[]>(INITIAL_MESSAGES)
  const [selectedSpecialtyId, setSelectedSpecialtyId] = useState<string | null>(null)
  const [emergencyReason, setEmergencyReason] = useState<string | null>(null)
  const [draftMessage, setDraftMessage] = useState('')
  const [redirectTarget, setRedirectTarget] = useState<{
    doctorName: string
    schedule: PublishedScheduleEntry
  } | null>(null)

  const handleSelectScenario = (next: DiscoveryScenario) => {
    setScenario(next)
    if (next === 'consent') {
      setConsented(false)
      setEmergencyReason(null)
    } else if (next === 'emergency') {
      setConsented(true)
      setEmergencyReason(
        'Your message mentions chest pain with shortness of breath. Please seek emergency care right away rather than waiting for a clinic appointment.',
      )
    } else {
      setConsented(true)
      setEmergencyReason(null)
    }
  }

  const handleAcceptConsent = () => {
    setConsented(true)
    setConsentTimestamp('Just now')
    if (scenario === 'consent') {
      setScenario('shortlist')
    }
  }

  const handleUpdateIntake = (next: StructuredIntakeState) => {
    setIntake(next)
    const hit = hasEmergencyTerm(next.symptoms.join(' '))
    if (hit) {
      setEmergencyReason(hit)
      setScenario('emergency')
    }
  }

  const handleSendMessage = () => {
    const trimmed = draftMessage.trim()
    if (!trimmed) return

    const newTurn: ChatTurn = {
      id: `m-${Date.now()}`,
      role: 'patient',
      text: trimmed,
      timestamp: 'Just now',
    }
    setMessages((prev) => [...prev, newTurn])
    setDraftMessage('')

    const hit = hasEmergencyTerm(trimmed)
    if (hit) {
      setEmergencyReason(hit)
      setScenario('emergency')
      return
    }

    setMessages((prev) => [
      ...prev,
      {
        id: `m-reply-${Date.now()}`,
        role: 'assistant',
        text: 'I have updated Your Health Summary and refreshed the doctor list. Please check the hospital website to confirm live appointment availability.',
        timestamp: 'Just now',
      },
    ])
    setScenario('shortlist')
  }

  const sharedProps = {
    scenario,
    consented,
    consentTimestamp,
    isGuest: true,
    intake,
    messages,
    selectedSpecialtyId,
    specialties: MOCK_SPECIALTIES,
    doctors: MOCK_DOCTORS,
    emergencyReason,
    draftMessage,
    redirectTarget,
    onSetScenario: handleSelectScenario,
    onAcceptConsent: handleAcceptConsent,
    onUpdateIntake: handleUpdateIntake,
    onSelectSpecialty: setSelectedSpecialtyId,
    onDraftChange: setDraftMessage,
    onSendMessage: handleSendMessage,
    onTriggerEmergency: (reason: string) => {
      setEmergencyReason(reason)
      setScenario('emergency')
    },
    onClarifyNonEmergency: () => {
      setEmergencyReason(null)
      setIntake(INITIAL_INTAKE)
      setScenario('shortlist')
    },
    onOpenRedirect: (doctorName: string, schedule: PublishedScheduleEntry) =>
      setRedirectTarget({ doctorName, schedule }),
    onCloseRedirect: () => setRedirectTarget(null),
  }

  return (
    <div className="relative">
      {/* Throwaway Scenario State Control Strip */}
      <div className="border-b border-amber-300/70 bg-amber-50 px-4 py-2 text-xs text-amber-950">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2">
          <span className="font-semibold">
            Prototype Scenario State (in-memory):
          </span>
          <div className="flex flex-wrap gap-1.5">
            {SCENARIOS.map((item) => (
              <button
                key={item.key}
                type="button"
                onClick={() => handleSelectScenario(item.key)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                  scenario === item.key
                    ? 'bg-amber-900 text-white'
                    : 'border border-amber-300 bg-white text-amber-900 hover:bg-amber-100'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {variant === 'A' && <DiscoveryVariantA {...sharedProps} />}
      {variant === 'B' && <DiscoveryVariantB {...sharedProps} />}
      {variant === 'C' && <DiscoveryVariantC {...sharedProps} />}

      {/* External Booking Redirect Notice Dialog */}
      {redirectTarget && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4"
        >
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-3">
              <h3 className="text-base font-semibold text-slate-900">
                Opening the hospital website
              </h3>
              <button
                type="button"
                onClick={() => setRedirectTarget(null)}
                className="text-slate-400 hover:text-slate-700"
                aria-label="Close"
              >
                <X className="size-4" />
              </button>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              MediBridge AI does not book appointments or guarantee open slots. You are opening{' '}
              <strong>{redirectTarget.schedule.sourceName}</strong> to check live availability
              for <strong>{redirectTarget.doctorName}</strong> at{' '}
              <strong>{redirectTarget.schedule.hospitalName}</strong>.
            </p>
            <div className="mt-3 rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
              <p>
                <strong>Listed clinic hours:</strong> {redirectTarget.schedule.days} ·{' '}
                {redirectTarget.schedule.timeWindow}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                Last checked {redirectTarget.schedule.observedDaysAgo} days ago on{' '}
                {redirectTarget.schedule.sourceName}
              </p>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRedirectTarget(null)}
                className="rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Stay on MediBridge
              </button>
              <a
                href={redirectTarget.schedule.bookingUrl}
                target="_blank"
                rel="noreferrer"
                onClick={() => setRedirectTarget(null)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-800"
              >
                Go to hospital website
                <ExternalLink className="size-3.5" />
              </a>
            </div>
          </div>
        </div>
      )}

      <PrototypeSwitcher
        surface="discovery"
        variants={VARIANTS}
        current={variant}
        onSelect={(next) =>
          navigate({
            search: { variant: next },
            replace: true,
          })
        }
      />
    </div>
  )
}
