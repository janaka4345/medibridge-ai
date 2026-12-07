import { useMemo } from 'react'

import {
  COPY_SLOT_META,
  computeRulesetDiff,
  formatCategoryLabel,
  formatMappingWeightLabel,
  formatOutcomeLabel,
  formatPredicatePlainEnglish,
  formatRulesetStatusLabel,
  formatSpecialtyName,
} from './ruleset-model'
import type { ClinicalRulesetRecord } from './types'
import { Badge } from '@/components/ui/badge'

interface RulesetDiffViewProps {
  selected: ClinicalRulesetRecord
  allRulesets: ClinicalRulesetRecord[]
  baselineId: string
  onBaselineChange: (baselineId: string) => void
  specialtyNameByCode: ReadonlyMap<string, string>
}

export function RulesetDiffView({
  selected,
  allRulesets,
  baselineId,
  onBaselineChange,
  specialtyNameByCode,
}: RulesetDiffViewProps) {
  const comparableRulesets = useMemo(
    () => allRulesets.filter((r) => r.id !== selected.id),
    [allRulesets, selected.id],
  )

  const baseline = useMemo(
    () =>
      comparableRulesets.find((r) => r.id === baselineId) ??
      comparableRulesets.at(0),
    [comparableRulesets, baselineId],
  )

  const diff = useMemo(() => {
    if (!baseline) return null
    return computeRulesetDiff(baseline.payload, selected.payload)
  }, [baseline, selected.payload])

  if (!baseline || !diff) {
    return (
      <div className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">
        Create another version to compare changes side by side.
      </div>
    )
  }

  return (
    <div className="space-y-6" data-testid="ruleset-diff-view">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/30 p-4">
        <div className="space-y-0.5">
          <p className="text-sm font-medium text-foreground">
            Comparing Version {selected.version} against Version{' '}
            {baseline.version}
          </p>
          <p className="text-xs text-muted-foreground">
            {diff.totalChanges === 0
              ? 'No differences found between these two versions.'
              : `${diff.totalChanges} clinical ${diff.totalChanges === 1 ? 'change' : 'changes'} detected across safety rules, specialty mappings, and patient guidance.`}
          </p>
        </div>

        <label className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
          <span>Compare against</span>
          <select
            aria-label="Compare against version"
            value={baseline.id}
            onChange={(event) => onBaselineChange(event.target.value)}
            className="h-9 rounded-md border border-input bg-background px-3 text-sm text-foreground"
          >
            {comparableRulesets.map((item) => (
              <option key={item.id} value={item.id}>
                v{item.version} ({formatRulesetStatusLabel(item.status)}
                {item.isActive ? ' • Currently Live' : ''})
              </option>
            ))}
          </select>
        </label>
      </div>

      {diff.totalChanges === 0 ? (
        <div className="rounded-lg border border-border p-6 text-center text-sm text-muted-foreground">
          Version {selected.version} has identical rules, specialty mappings,
          and patient guidance text to Version {baseline.version}.
        </div>
      ) : null}

      {diff.rules.added.length > 0 ||
      diff.rules.modified.length > 0 ||
      diff.rules.removed.length > 0 ? (
        <section className="space-y-3" aria-label="Safety rule differences">
          <h3 className="text-sm font-semibold text-foreground">
            Emergency &amp; Urgent Care Rules (
            {diff.rules.added.length +
              diff.rules.modified.length +
              diff.rules.removed.length}
            )
          </h3>

          {diff.rules.added.map((rule) => (
            <div
              key={`added-${rule.rule_id}`}
              className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-4 text-sm"
            >
              <div className="flex flex-wrap items-center gap-2">
                <Badge className="border-emerald-300 bg-emerald-100 text-emerald-900">
                  Added Rule
                </Badge>
                <span className="font-medium text-foreground">
                  {formatCategoryLabel(rule.clinical_category)}
                </span>
                <Badge variant="outline">
                  {formatOutcomeLabel(rule.outcome)}
                </Badge>
                <span className="text-xs text-muted-foreground">
                  Priority {rule.priority}
                </span>
              </div>
              <p className="mt-2 text-xs text-emerald-950">
                {formatPredicatePlainEnglish(rule.predicate)}
              </p>
            </div>
          ))}

          {diff.rules.modified.map(({ before, after }) => (
            <div
              key={`modified-${after.rule_id}`}
              className="rounded-lg border border-amber-200 bg-amber-50/40 p-4 text-sm"
            >
              <div className="flex flex-wrap items-center gap-2">
                <Badge className="border-amber-300 bg-amber-100 text-amber-900">
                  Updated Rule
                </Badge>
                <span className="font-medium text-foreground">
                  {formatCategoryLabel(after.clinical_category)}
                </span>
                <Badge variant="outline">
                  {formatOutcomeLabel(after.outcome)}
                </Badge>
              </div>
              <div className="mt-3 grid gap-2 text-xs md:grid-cols-2">
                <div className="rounded-md border border-rose-200 bg-rose-50/60 p-3">
                  <p className="font-medium text-rose-800">
                    Previous (Priority {before.priority})
                  </p>
                  <p className="mt-1 text-rose-900 line-through">
                    {formatPredicatePlainEnglish(before.predicate)}
                  </p>
                </div>
                <div className="rounded-md border border-emerald-200 bg-emerald-50/60 p-3">
                  <p className="font-medium text-emerald-800">
                    Updated (Priority {after.priority})
                  </p>
                  <p className="mt-1 font-medium text-emerald-950">
                    {formatPredicatePlainEnglish(after.predicate)}
                  </p>
                </div>
              </div>
            </div>
          ))}

          {diff.rules.removed.map((rule) => (
            <div
              key={`removed-${rule.rule_id}`}
              className="rounded-lg border border-rose-200 bg-rose-50/50 p-4 text-sm"
            >
              <div className="flex flex-wrap items-center gap-2">
                <Badge className="border-rose-300 bg-rose-100 text-rose-900">
                  Removed Rule
                </Badge>
                <span className="font-medium text-foreground line-through">
                  {formatCategoryLabel(rule.clinical_category)}
                </span>
              </div>
              <p className="mt-2 text-xs text-rose-900 line-through">
                {formatPredicatePlainEnglish(rule.predicate)}
              </p>
            </div>
          ))}
        </section>
      ) : null}

      {diff.mappings.added.length > 0 ||
      diff.mappings.modified.length > 0 ||
      diff.mappings.removed.length > 0 ? (
        <section
          className="space-y-3"
          aria-label="Specialty mapping differences"
        >
          <h3 className="text-sm font-semibold text-foreground">
            Symptom-to-Specialty Mappings (
            {diff.mappings.added.length +
              diff.mappings.modified.length +
              diff.mappings.removed.length}
            )
          </h3>

          {diff.mappings.added.map((mapping) => (
            <div
              key={`added-map-${mapping.mapping_id}`}
              className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-4 text-sm"
            >
              <div className="flex flex-wrap items-center gap-2">
                <Badge className="border-emerald-300 bg-emerald-100 text-emerald-900">
                  Added Mapping
                </Badge>
                <span className="font-medium text-foreground">
                  {formatSpecialtyName(
                    mapping.specialty_code,
                    specialtyNameByCode,
                  )}
                </span>
                <Badge variant="outline">
                  {formatMappingWeightLabel(mapping.weight)}
                </Badge>
              </div>
              <p className="mt-2 text-xs text-emerald-950">
                Patient phrases: {mapping.phrases.join(', ')}
              </p>
            </div>
          ))}

          {diff.mappings.modified.map(({ before, after }) => (
            <div
              key={`modified-map-${after.mapping_id}`}
              className="rounded-lg border border-amber-200 bg-amber-50/40 p-4 text-sm"
            >
              <div className="flex flex-wrap items-center gap-2">
                <Badge className="border-amber-300 bg-amber-100 text-amber-900">
                  Updated Mapping
                </Badge>
                <span className="font-medium text-foreground">
                  {formatSpecialtyName(
                    after.specialty_code,
                    specialtyNameByCode,
                  )}
                </span>
              </div>
              <div className="mt-3 grid gap-2 text-xs md:grid-cols-2">
                <div className="rounded-md border border-rose-200 bg-rose-50/60 p-3">
                  <p className="font-medium text-rose-800">
                    Previous ({formatMappingWeightLabel(before.weight)})
                  </p>
                  <p className="mt-1 text-rose-900 line-through">
                    {before.phrases.join(', ')}
                  </p>
                </div>
                <div className="rounded-md border border-emerald-200 bg-emerald-50/60 p-3">
                  <p className="font-medium text-emerald-800">
                    Updated ({formatMappingWeightLabel(after.weight)})
                  </p>
                  <p className="mt-1 font-medium text-emerald-950">
                    {after.phrases.join(', ')}
                  </p>
                </div>
              </div>
            </div>
          ))}

          {diff.mappings.removed.map((mapping) => (
            <div
              key={`removed-map-${mapping.mapping_id}`}
              className="rounded-lg border border-rose-200 bg-rose-50/50 p-4 text-sm"
            >
              <div className="flex flex-wrap items-center gap-2">
                <Badge className="border-rose-300 bg-rose-100 text-rose-900">
                  Removed Mapping
                </Badge>
                <span className="font-medium text-foreground line-through">
                  {formatSpecialtyName(
                    mapping.specialty_code,
                    specialtyNameByCode,
                  )}
                </span>
              </div>
              <p className="mt-2 text-xs text-rose-900 line-through">
                {mapping.phrases.join(', ')}
              </p>
            </div>
          ))}
        </section>
      ) : null}

      {diff.copyChanges.length > 0 ? (
        <section
          className="space-y-3"
          aria-label="Patient guidance copy differences"
        >
          <h3 className="text-sm font-semibold text-foreground">
            Patient Guidance Copy ({diff.copyChanges.length})
          </h3>

          {diff.copyChanges.map((change) => (
            <div
              key={change.slot}
              className="rounded-lg border border-amber-200 bg-amber-50/40 p-4 text-sm"
            >
              <p className="font-medium text-foreground">
                {COPY_SLOT_META[change.slot].label}
              </p>
              <div className="mt-3 grid gap-2 text-xs md:grid-cols-2">
                <div className="rounded-md border border-rose-200 bg-rose-50/60 p-3">
                  <p className="font-medium text-rose-800">Previous message</p>
                  <p className="mt-1 text-rose-900 line-through">
                    {change.before}
                  </p>
                </div>
                <div className="rounded-md border border-emerald-200 bg-emerald-50/60 p-3">
                  <p className="font-medium text-emerald-800">
                    Updated message
                  </p>
                  <p className="mt-1 font-medium text-emerald-950">
                    {change.after}
                  </p>
                </div>
              </div>
            </div>
          ))}
        </section>
      ) : null}
    </div>
  )
}
