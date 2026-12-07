import {
  AlertTriangle,
  FileDiff,
  History,
  MessageSquareText,
  ShieldAlert,
  Stethoscope,
} from 'lucide-react'
import { useMemo, useState } from 'react'

import { RulesetDiffView } from './ruleset-diff-view'
import {
  COPY_SLOT_META,
  COPY_SLOT_ORDER,
  formatAuditActionLabel,
  formatCategoryLabel,
  formatMappingWeightLabel,
  formatOutcomeLabel,
  formatPassScopeLabel,
  formatPredicatePlainEnglish,
  formatRulesetStatusLabel,
  formatSpecialtyName,
  formatTimestamp,
} from './ruleset-model'
import type {
  ClinicalRulesetAuditEntry,
  ClinicalRulesetRecord,
  SafetyOutcome,
} from './types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'

export type DetailTab = 'rules' | 'mappings' | 'copy' | 'diff' | 'audit'

interface RulesetDetailTabsProps {
  selected: ClinicalRulesetRecord
  allRulesets: ClinicalRulesetRecord[]
  activeTab: DetailTab
  onTabChange: (tab: DetailTab) => void
  baselineId: string
  onBaselineChange: (id: string) => void
  specialtyNameByCode: ReadonlyMap<string, string>
  auditLogs: ClinicalRulesetAuditEntry[]
  auditLoading: boolean
  auditError: string | null
}

export function RulesetDetailTabs({
  selected,
  allRulesets,
  activeTab,
  onTabChange,
  baselineId,
  onBaselineChange,
  specialtyNameByCode,
  auditLogs,
  auditLoading,
  auditError,
}: RulesetDetailTabsProps) {
  const [outcomeFilter, setOutcomeFilter] = useState<'all' | SafetyOutcome>(
    'all',
  )
  const [specialtyFilter, setSpecialtyFilter] = useState<string>('all')

  const filteredRules = useMemo(() => {
    const sorted = [...selected.payload.red_flag_rules].sort(
      (a, b) => b.priority - a.priority,
    )
    if (outcomeFilter === 'all') return sorted
    return sorted.filter((rule) => rule.outcome === outcomeFilter)
  }, [selected.payload.red_flag_rules, outcomeFilter])

  const uniqueSpecialtyCodes = useMemo(() => {
    const codes = new Set(
      selected.payload.symptom_specialty_mappings.map((m) => m.specialty_code),
    )
    return Array.from(codes).sort((a, b) =>
      formatSpecialtyName(a, specialtyNameByCode).localeCompare(
        formatSpecialtyName(b, specialtyNameByCode),
      ),
    )
  }, [selected.payload.symptom_specialty_mappings, specialtyNameByCode])

  const filteredMappings = useMemo(() => {
    if (specialtyFilter === 'all') {
      return selected.payload.symptom_specialty_mappings
    }
    return selected.payload.symptom_specialty_mappings.filter(
      (m) => m.specialty_code === specialtyFilter,
    )
  }, [selected.payload.symptom_specialty_mappings, specialtyFilter])

  const emergencyCount = selected.payload.red_flag_rules.filter(
    (r) => r.outcome === 'emergency',
  ).length
  const urgentCount = selected.payload.red_flag_rules.filter(
    (r) => r.outcome === 'urgent_same_day',
  ).length

  return (
    <div className="space-y-4">
      <div
        role="tablist"
        aria-label="Clinical guidance sections"
        className="flex flex-wrap gap-1.5 border-b border-border pb-3"
      >
        <Button
          type="button"
          role="tab"
          aria-selected={activeTab === 'rules'}
          variant={activeTab === 'rules' ? 'default' : 'ghost'}
          size="sm"
          onClick={() => onTabChange('rules')}
        >
          <ShieldAlert className="mr-1.5 size-3.5" aria-hidden="true" />
          Safety Rules ({selected.payload.red_flag_rules.length})
        </Button>

        <Button
          type="button"
          role="tab"
          aria-selected={activeTab === 'mappings'}
          variant={activeTab === 'mappings' ? 'default' : 'ghost'}
          size="sm"
          onClick={() => onTabChange('mappings')}
        >
          <Stethoscope className="mr-1.5 size-3.5" aria-hidden="true" />
          Specialty Mappings (
          {selected.payload.symptom_specialty_mappings.length})
        </Button>

        <Button
          type="button"
          role="tab"
          aria-selected={activeTab === 'copy'}
          variant={activeTab === 'copy' ? 'default' : 'ghost'}
          size="sm"
          onClick={() => onTabChange('copy')}
        >
          <MessageSquareText className="mr-1.5 size-3.5" aria-hidden="true" />
          Patient Guidance Copy (5)
        </Button>

        <Button
          type="button"
          role="tab"
          aria-selected={activeTab === 'diff'}
          variant={activeTab === 'diff' ? 'default' : 'ghost'}
          size="sm"
          onClick={() => onTabChange('diff')}
        >
          <FileDiff className="mr-1.5 size-3.5" aria-hidden="true" />
          Compare Versions
        </Button>

        <Button
          type="button"
          role="tab"
          aria-selected={activeTab === 'audit'}
          variant={activeTab === 'audit' ? 'default' : 'ghost'}
          size="sm"
          onClick={() => onTabChange('audit')}
        >
          <History className="mr-1.5 size-3.5" aria-hidden="true" />
          Governance History
        </Button>
      </div>

      {activeTab === 'rules' ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              <Button
                type="button"
                size="sm"
                variant={outcomeFilter === 'all' ? 'secondary' : 'outline'}
                onClick={() => setOutcomeFilter('all')}
              >
                All Rules ({selected.payload.red_flag_rules.length})
              </Button>
              <Button
                type="button"
                size="sm"
                variant={
                  outcomeFilter === 'emergency' ? 'secondary' : 'outline'
                }
                onClick={() => setOutcomeFilter('emergency')}
              >
                Emergency — 1990 / ETU ({emergencyCount})
              </Button>
              <Button
                type="button"
                size="sm"
                variant={
                  outcomeFilter === 'urgent_same_day' ? 'secondary' : 'outline'
                }
                onClick={() => setOutcomeFilter('urgent_same_day')}
              >
                Same-Day Urgent Care ({urgentCount})
              </Button>
            </div>
          </div>

          <div className="space-y-3">
            {filteredRules.map((rule) => (
              <article
                key={rule.rule_id}
                className="rounded-lg border border-border bg-card p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-foreground">
                      {formatCategoryLabel(rule.clinical_category)}
                    </h3>
                    <Badge
                      variant={
                        rule.outcome === 'emergency'
                          ? 'destructive'
                          : 'secondary'
                      }
                    >
                      {formatOutcomeLabel(rule.outcome)}
                    </Badge>
                    {rule.copy_slot === 'emergency_self_harm' ? (
                      <Badge variant="outline">
                        Includes 1926 Crisis Helpline
                      </Badge>
                    ) : null}
                  </div>
                  <div className="flex items-center gap-3 text-xs text-muted-foreground">
                    <span>Priority {rule.priority}</span>
                    <span>•</span>
                    <span>{formatPassScopeLabel(rule.applies_to)}</span>
                  </div>
                </div>

                <p className="mt-2 text-sm text-muted-foreground">
                  {formatPredicatePlainEnglish(rule.predicate)}
                </p>
              </article>
            ))}
          </div>
        </div>
      ) : null}

      {activeTab === 'mappings' ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-muted-foreground">
              Covers {uniqueSpecialtyCodes.length} canonical specialties.
              General Medicine is always included as a safe fallback option.
            </p>
            <label className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
              <span>Filter by specialty</span>
              <select
                aria-label="Filter mappings by specialty"
                value={specialtyFilter}
                onChange={(event) => setSpecialtyFilter(event.target.value)}
                className="h-9 rounded-md border border-input bg-background px-3 text-sm text-foreground"
              >
                <option value="all">
                  All Specialties ({uniqueSpecialtyCodes.length})
                </option>
                {uniqueSpecialtyCodes.map((code) => (
                  <option key={code} value={code}>
                    {formatSpecialtyName(code, specialtyNameByCode)}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            {filteredMappings.map((mapping) => (
              <article
                key={mapping.mapping_id}
                className="rounded-lg border border-border bg-card p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-foreground">
                    {formatSpecialtyName(
                      mapping.specialty_code,
                      specialtyNameByCode,
                    )}
                  </h3>
                  <Badge variant="outline">
                    {formatMappingWeightLabel(mapping.weight)}
                  </Badge>
                </div>
                <p className="mt-2 text-xs text-muted-foreground">
                  <span className="font-medium text-foreground">
                    Patient phrases:
                  </span>{' '}
                  {mapping.phrases.join(', ')}
                </p>
                {mapping.symptom_tags.length > 0 ? (
                  <p className="mt-1 text-xs text-muted-foreground">
                    <span className="font-medium text-foreground">
                      Health summary symptoms:
                    </span>{' '}
                    {mapping.symptom_tags
                      .map((tag) => tag.replace(/_/g, ' '))
                      .join(', ')}
                  </p>
                ) : null}
              </article>
            ))}
          </div>
        </div>
      ) : null}

      {activeTab === 'copy' ? (
        <div className="space-y-3">
          {COPY_SLOT_ORDER.map((slot) => (
            <article
              key={slot}
              className="rounded-lg border border-border bg-card p-4"
            >
              <div className="space-y-0.5">
                <h3 className="text-sm font-semibold text-foreground">
                  {COPY_SLOT_META[slot].label}
                </h3>
                <p className="text-xs text-muted-foreground">
                  {COPY_SLOT_META[slot].description}
                </p>
              </div>
              <p className="mt-3 rounded-md bg-muted/40 p-3 text-sm leading-relaxed text-foreground">
                {selected.payload.clinical_copy[slot]}
              </p>
            </article>
          ))}
        </div>
      ) : null}

      {activeTab === 'diff' ? (
        <RulesetDiffView
          selected={selected}
          allRulesets={allRulesets}
          baselineId={baselineId}
          onBaselineChange={onBaselineChange}
          specialtyNameByCode={specialtyNameByCode}
        />
      ) : null}

      {activeTab === 'audit' ? (
        <div className="space-y-4" data-testid="governance-audit-log">
          <div className="rounded-lg border border-border bg-muted/30 px-4 py-3 text-xs text-muted-foreground">
            This governance history is permanent and read-only. Every draft
            creation, review submission, clinical approval, and activation is
            recorded in order.
          </div>

          {auditLoading ? (
            <div className="flex items-center gap-2 py-6 text-sm text-muted-foreground">
              <Spinner />
              <span>Loading governance history...</span>
            </div>
          ) : auditError ? (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive"
            >
              <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
              <span>{auditError}</span>
            </div>
          ) : auditLogs.length === 0 ? (
            <p className="py-6 text-sm text-muted-foreground">
              No governance history entries recorded yet for this version.
            </p>
          ) : (
            <ol className="space-y-3">
              {auditLogs.map((entry) => (
                <li
                  key={entry.id}
                  data-testid="audit-log-entry"
                  className="rounded-lg border border-border bg-card p-4 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-foreground">
                        {formatAuditActionLabel(entry.action)}
                      </span>
                      <Badge variant="outline">
                        {entry.fromStatus
                          ? `${formatRulesetStatusLabel(entry.fromStatus)} → ${formatRulesetStatusLabel(entry.toStatus)}`
                          : formatRulesetStatusLabel(entry.toStatus)}
                      </Badge>
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {formatTimestamp(entry.createdAt)}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-muted-foreground">
                    Recorded by:{' '}
                    <span className="font-medium text-foreground">
                      {entry.actorLabel === 'system_seed'
                        ? 'System Setup'
                        : entry.actorLabel || 'Clinical Reviewer'}
                    </span>
                  </p>
                  {entry.reason ? (
                    <p className="mt-2 rounded-md bg-muted/40 px-3 py-2 text-xs text-foreground">
                      {entry.reason}
                    </p>
                  ) : null}
                </li>
              ))}
            </ol>
          )}
        </div>
      ) : null}
    </div>
  )
}
