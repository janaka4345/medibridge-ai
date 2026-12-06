import { Plus, RefreshCw, X } from 'lucide-react'
import { useEffect, useState } from 'react'

import {
  formatDurationHours,
  formatSymptomLabel,
  parseDurationInputToHours,
} from './types'
import type { AgeBand, DiscoveryIntake, IntakeEditPatch } from './types'
import { Button } from '@/components/ui/button'
import { SRI_LANKA_DISTRICTS } from '@/features/directory/formatters'

interface HealthSummaryCardProps {
  intake: DiscoveryIntake
  disabled: boolean
  isUpdating: boolean
  canSubmitEdit: boolean
  onSubmitPatch: (patch: IntakeEditPatch) => void
}

const AGE_BAND_OPTIONS: ReadonlyArray<{ value: AgeBand; label: string }> = [
  { value: 'unknown', label: 'Not specified' },
  { value: 'infant_under_1', label: 'Infant (under 1)' },
  { value: 'child_1_to_12', label: 'Child (1–12)' },
  { value: 'adolescent_13_to_17', label: 'Teen (13–17)' },
  { value: 'adult_18_to_64', label: 'Adult (18–64)' },
  { value: 'older_adult_65_plus', label: 'Older adult (65+)' },
]

export function HealthSummaryCard({
  intake,
  disabled,
  isUpdating,
  canSubmitEdit,
  onSubmitPatch,
}: HealthSummaryCardProps) {
  const [newSymptom, setNewSymptom] = useState('')
  const [durationDraft, setDurationDraft] = useState(() =>
    formatDurationHours(intake.duration_hours),
  )

  useEffect(() => {
    setDurationDraft(formatDurationHours(intake.duration_hours))
  }, [intake.duration_hours])

  function handleAddSymptom() {
    const trimmed = newSymptom.trim()
    if (!trimmed || disabled || !canSubmitEdit) {
      return
    }
    const normalized = trimmed.toLowerCase().replace(/\s+/g, ' ')
    const nextSymptoms = Array.from(new Set([...intake.symptoms, normalized]))
    setNewSymptom('')
    onSubmitPatch({ symptoms: nextSymptoms })
  }

  function handleRemoveSymptom(symptom: string) {
    if (disabled || !canSubmitEdit) {
      return
    }
    const nextSymptoms = intake.symptoms.filter((s) => s !== symptom)
    onSubmitPatch({ symptoms: nextSymptoms })
  }

  function handleDurationCommit() {
    if (disabled || !canSubmitEdit) {
      return
    }
    const trimmed = durationDraft.trim()
    if (!trimmed) {
      if (intake.duration_hours !== null) {
        onSubmitPatch({ durationHours: null })
      }
      return
    }
    const parsed = parseDurationInputToHours(trimmed)
    if (parsed !== null && parsed !== intake.duration_hours) {
      onSubmitPatch({ durationHours: parsed })
    }
  }

  return (
    <section
      aria-label="Your Health Summary"
      data-testid="health-summary-card"
      className="rounded-xl border border-border bg-card p-4 shadow-xs"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-foreground">
          Your Health Summary
        </h3>
        <span className="inline-flex items-center gap-1.5 text-[11px] text-muted-foreground">
          {isUpdating ? (
            <>
              <RefreshCw className="size-3 animate-spin" aria-hidden="true" />
              Updating suggestions…
            </>
          ) : (
            'Edit anytime · Suggestions update automatically'
          )}
        </span>
      </div>

      {/* Symptom chips */}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {intake.symptoms.length === 0 ? (
          <span className="text-xs text-muted-foreground">
            Symptoms you share in chat will appear here so you can review or
            edit them.
          </span>
        ) : (
          intake.symptoms.map((sym) => (
            <span
              key={sym}
              className="inline-flex items-center gap-1 rounded-md border border-primary/25 bg-primary/10 px-2.5 py-1 text-xs font-medium text-foreground"
            >
              {formatSymptomLabel(sym)}
              <button
                type="button"
                disabled={disabled || !canSubmitEdit}
                aria-label={`Remove ${formatSymptomLabel(sym)}`}
                onClick={() => handleRemoveSymptom(sym)}
                className="text-primary transition-colors hover:text-destructive disabled:opacity-40"
              >
                <X className="size-3" aria-hidden="true" />
              </button>
            </span>
          ))
        )}

        <div className="inline-flex items-center gap-1">
          <input
            type="text"
            value={newSymptom}
            disabled={disabled || !canSubmitEdit}
            onChange={(e) => setNewSymptom(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault()
                handleAddSymptom()
              }
            }}
            placeholder="Add symptom…"
            aria-label="Add symptom"
            className="w-36 rounded-md border border-input bg-background px-2 py-1 text-xs text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          />
          <Button
            type="button"
            size="icon-xs"
            variant="secondary"
            disabled={disabled || !canSubmitEdit || !newSymptom.trim()}
            onClick={handleAddSymptom}
            aria-label="Add symptom"
          >
            <Plus className="size-3.5" aria-hidden="true" />
          </Button>
        </div>
      </div>

      {/* Duration, Age Group, District */}
      <div className="mt-3 grid grid-cols-1 gap-3 border-t border-border/70 pt-3 text-xs sm:grid-cols-3">
        <label className="block">
          <span className="text-muted-foreground">How long</span>
          <input
            type="text"
            value={durationDraft}
            disabled={disabled || !canSubmitEdit}
            onChange={(e) => setDurationDraft(e.target.value)}
            onBlur={handleDurationCommit}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault()
                handleDurationCommit()
              }
            }}
            placeholder="e.g. 3 days"
            className="mt-1 w-full rounded-md border border-input bg-background px-2 py-1.5 text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          />
        </label>

        <label className="block">
          <span className="text-muted-foreground">Age group</span>
          <select
            value={intake.age_band}
            disabled={disabled || !canSubmitEdit}
            onChange={(e) =>
              onSubmitPatch({ ageBand: e.target.value as AgeBand })
            }
            className="mt-1 w-full rounded-md border border-input bg-background px-2 py-1.5 text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          >
            {AGE_BAND_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>

        <label className="block">
          <span className="text-muted-foreground">District</span>
          <select
            value={intake.district ?? ''}
            disabled={disabled || !canSubmitEdit}
            onChange={(e) =>
              onSubmitPatch({ district: e.target.value || null })
            }
            className="mt-1 w-full rounded-md border border-input bg-background px-2 py-1.5 text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
          >
            <option value="">Any district</option>
            {SRI_LANKA_DISTRICTS.map((dist) => (
              <option key={dist} value={dist}>
                {dist}
              </option>
            ))}
          </select>
        </label>
      </div>
    </section>
  )
}
