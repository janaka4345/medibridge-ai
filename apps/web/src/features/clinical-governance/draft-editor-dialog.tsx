import { Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'

import {
  AGE_BAND_LABELS,
  CANONICAL_SPECIALTY_FALLBACKS,
  COPY_SLOT_META,
  COPY_SLOT_ORDER,
  ONSET_LABELS,
  PREGNANCY_LABELS,
  SEVERITY_LABELS,
  buildPredicateFromStructuredFields,
  extractStructuredRuleFields,
  formatCategoryLabel,
  formatMappingWeightLabel,
  formatOutcomeLabel,
  formatPredicatePlainEnglish,
  formatSpecialtyName,
  isSimpleStructuredPredicate,
} from './ruleset-model'
import type { StructuredRuleFields } from './ruleset-model'
import type {
  AgeBand,
  ClinicalCopySlots,
  ClinicalRulesetPayload,
  CopySlotName,
  MappingWeight,
  OnsetType,
  PregnancyStatus,
  RedFlagRule,
  RulePassScope,
  SafetyOutcome,
  SeverityLevel,
  SymptomSpecialtyMapping,
} from './types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'

type EditorSection = 'rules' | 'mappings' | 'copy'

interface DraftEditorDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  basePayload: ClinicalRulesetPayload
  suggestedVersion: string
  specialtyOptions: ReadonlyArray<{ code: string; name: string }>
  isSaving: boolean
  errorMessage: string | null
  onSubmitDraft: (
    payload: ClinicalRulesetPayload,
    changeSummary: string,
  ) => void
}

function splitCommaList(value: string): string[] {
  return value
    .split(/[\n,]/)
    .map((item) => item.trim().toLowerCase())
    .filter(Boolean)
}

function splitSymptomTagsInput(value: string): string[] {
  return splitCommaList(value).map((tag) => tag.replace(/\s+/g, '_'))
}

function formatSymptomTagsForInput(tags: string[]): string {
  return tags.map((tag) => tag.replace(/_/g, ' ')).join(', ')
}

function normalizeCategoryForSave(value: string): string {
  return (
    value
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_+|_+$/g, '') || 'general_emergency'
  )
}

function slugifyId(
  prefix: string,
  label: string,
  existing: Set<string>,
): string {
  const baseSlug = label
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 48)
  let candidate = `${prefix}_${baseSlug || 'custom'}`
  let counter = 2
  while (existing.has(candidate)) {
    candidate = `${prefix}_${baseSlug || 'custom'}_${counter}`
    counter += 1
  }
  return candidate
}

export function DraftEditorDialog({
  open,
  onOpenChange,
  basePayload,
  suggestedVersion,
  specialtyOptions,
  isSaving,
  errorMessage,
  onSubmitDraft,
}: DraftEditorDialogProps) {
  const [section, setSection] = useState<EditorSection>('rules')
  const [version, setVersion] = useState(suggestedVersion)
  const [changeSummary, setChangeSummary] = useState('')
  const [rules, setRules] = useState<RedFlagRule[]>(() =>
    structuredClone(basePayload.red_flag_rules),
  )
  const [mappings, setMappings] = useState<SymptomSpecialtyMapping[]>(() =>
    structuredClone(basePayload.symptom_specialty_mappings),
  )
  const [copySlots, setCopySlots] = useState<ClinicalCopySlots>(() => ({
    ...basePayload.clinical_copy,
  }))
  const [editingRuleIndex, setEditingRuleIndex] = useState<number | null>(null)
  const [editingMappingIndex, setEditingMappingIndex] = useState<number | null>(
    null,
  )
  const [validationError, setValidationError] = useState<string | null>(null)

  const effectiveSpecialties =
    specialtyOptions.length > 0
      ? specialtyOptions
      : CANONICAL_SPECIALTY_FALLBACKS
  const specialtyNameByCode = new Map(
    effectiveSpecialties.map((item) => [item.code, item.name]),
  )

  const handleUpdateRule = (index: number, updated: RedFlagRule) => {
    setRules((prev) => prev.map((item, i) => (i === index ? updated : item)))
  }

  const handleAddRule = () => {
    const existingIds = new Set(rules.map((r) => r.rule_id))
    const newRule: RedFlagRule = {
      rule_id: slugifyId('emg', 'new_warning', existingIds),
      outcome: 'emergency',
      applies_to: 'both',
      priority: 900,
      clinical_category: 'general_emergency',
      copy_slot: null,
      predicate: { phrase_any: ['severe sudden pain'] },
    }
    setRules((prev) => [newRule, ...prev])
    setEditingRuleIndex(0)
  }

  const handleRemoveRule = (index: number) => {
    setRules((prev) => prev.filter((_, i) => i !== index))
    if (editingRuleIndex === index) setEditingRuleIndex(null)
  }

  const handleUpdateMapping = (
    index: number,
    updated: SymptomSpecialtyMapping,
  ) => {
    setMappings((prev) => prev.map((item, i) => (i === index ? updated : item)))
  }

  const handleAddMapping = () => {
    const existingIds = new Set(mappings.map((m) => m.mapping_id))
    const newMapping: SymptomSpecialtyMapping = {
      mapping_id: slugifyId('map', 'general_medicine', existingIds),
      specialty_code: 'general_medicine',
      weight: 'primary',
      phrases: ['general checkup'],
      symptom_tags: ['general_checkup'],
    }
    setMappings((prev) => [newMapping, ...prev])
    setEditingMappingIndex(0)
  }

  const handleRemoveMapping = (index: number) => {
    setMappings((prev) => prev.filter((_, i) => i !== index))
    if (editingMappingIndex === index) setEditingMappingIndex(null)
  }

  const handleSave = (event: React.FormEvent) => {
    event.preventDefault()
    const cleanVersion = version.trim()
    if (!cleanVersion) {
      setValidationError('Please enter a version number for this draft.')
      return
    }
    if (rules.length === 0) {
      setValidationError('At least one emergency or urgent rule is required.')
      return
    }
    if (mappings.length === 0) {
      setValidationError(
        'At least one symptom-to-specialty mapping is required.',
      )
      return
    }
    for (const slot of COPY_SLOT_ORDER) {
      if (copySlots[slot].trim().length < 10) {
        setValidationError(
          `Please provide at least 10 characters for "${COPY_SLOT_META[slot].label}".`,
        )
        return
      }
    }
    setValidationError(null)

    const sanitizedMappings: SymptomSpecialtyMapping[] = mappings.map((m) => ({
      mapping_id: m.mapping_id,
      specialty_code: m.specialty_code,
      weight: m.weight,
      phrases: m.phrases,
      symptom_tags: m.symptom_tags,
    }))

    onSubmitDraft(
      {
        version: cleanVersion,
        red_flag_rules: rules,
        symptom_specialty_mappings: sanitizedMappings,
        clinical_copy: {
          emergency_default: copySlots.emergency_default.trim(),
          emergency_self_harm: copySlots.emergency_self_harm.trim(),
          urgent_same_day_banner: copySlots.urgent_same_day_banner.trim(),
          prose_guardrail_fallback: copySlots.prose_guardrail_fallback.trim(),
          unreviewed_dev_notice: copySlots.unreviewed_dev_notice.trim(),
        },
      },
      changeSummary.trim() || `Clinical guidance update v${cleanVersion}`,
    )
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex max-h-[90vh] max-w-4xl flex-col overflow-hidden p-0">
        <form
          onSubmit={handleSave}
          className="flex max-h-[90vh] flex-col overflow-hidden"
        >
          <DialogHeader className="border-b border-border px-6 py-4">
            <DialogTitle>Create New Clinical Guidance Draft</DialogTitle>
            <DialogDescription>
              Drafts are saved privately for clinical peer review. A second
              clinical reviewer must approve this version before it can go live.
            </DialogDescription>
          </DialogHeader>

          <div className="flex-1 space-y-5 overflow-y-auto px-6 py-4">
            {validationError || errorMessage ? (
              <div
                role="alert"
                className="rounded-md border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive"
              >
                {validationError ?? errorMessage}
              </div>
            ) : null}

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label
                  htmlFor="draft-version-input"
                  className="text-sm font-medium text-foreground"
                >
                  Version Number
                </label>
                <Input
                  id="draft-version-input"
                  value={version}
                  onChange={(event) => setVersion(event.target.value)}
                  placeholder="e.g. 1.1.0"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="draft-summary-input"
                  className="text-sm font-medium text-foreground"
                >
                  Summary of Clinical Changes
                </label>
                <Input
                  id="draft-summary-input"
                  value={changeSummary}
                  onChange={(event) => setChangeSummary(event.target.value)}
                  placeholder="Briefly describe what was updated for peer review"
                />
              </div>
            </div>

            <div
              role="tablist"
              aria-label="Draft editor sections"
              className="flex flex-wrap gap-2 border-b border-border pb-3"
            >
              <Button
                type="button"
                role="tab"
                aria-selected={section === 'rules'}
                variant={section === 'rules' ? 'default' : 'outline'}
                size="sm"
                onClick={() => setSection('rules')}
              >
                Emergency &amp; Urgent Rules ({rules.length})
              </Button>
              <Button
                type="button"
                role="tab"
                aria-selected={section === 'mappings'}
                variant={section === 'mappings' ? 'default' : 'outline'}
                size="sm"
                onClick={() => setSection('mappings')}
              >
                Specialty Mappings ({mappings.length})
              </Button>
              <Button
                type="button"
                role="tab"
                aria-selected={section === 'copy'}
                variant={section === 'copy' ? 'default' : 'outline'}
                size="sm"
                onClick={() => setSection('copy')}
              >
                Patient Guidance Copy (5)
              </Button>
            </div>

            {section === 'rules' ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <p className="text-xs text-muted-foreground">
                    Configure warning signs using plain patient phrases and
                    health summary fields.
                  </p>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={handleAddRule}
                  >
                    <Plus className="mr-1.5 size-3.5" aria-hidden="true" />
                    Add Safety Rule
                  </Button>
                </div>

                {rules.map((rule, index) => {
                  const isEditing = editingRuleIndex === index
                  const isSimplePredicate = isSimpleStructuredPredicate(
                    rule.predicate,
                  )
                  const fields = extractStructuredRuleFields(rule.predicate)
                  const updateRuleFields = (
                    patch: Partial<StructuredRuleFields>,
                  ) => {
                    handleUpdateRule(index, {
                      ...rule,
                      predicate: buildPredicateFromStructuredFields({
                        ...fields,
                        ...patch,
                      }),
                    })
                  }

                  return (
                    <div
                      key={rule.rule_id}
                      className="rounded-lg border border-border p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-medium text-foreground">
                            {formatCategoryLabel(rule.clinical_category)}
                          </span>
                          <Badge
                            variant={
                              rule.outcome === 'emergency'
                                ? 'destructive'
                                : 'secondary'
                            }
                          >
                            {formatOutcomeLabel(rule.outcome)}
                          </Badge>
                          <span className="text-xs text-muted-foreground">
                            Priority {rule.priority}
                          </span>
                        </div>

                        <div className="flex items-center gap-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              setEditingRuleIndex(isEditing ? null : index)
                            }
                          >
                            {isEditing ? 'Done Editing' : 'Edit Rule'}
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            aria-label={`Remove ${formatCategoryLabel(rule.clinical_category)}`}
                            onClick={() => handleRemoveRule(index)}
                            disabled={rules.length <= 1}
                          >
                            <Trash2 className="size-3.5 text-muted-foreground" />
                          </Button>
                        </div>
                      </div>

                      {!isEditing ? (
                        <p className="mt-2 text-xs text-muted-foreground">
                          {formatPredicatePlainEnglish(rule.predicate)}
                        </p>
                      ) : (
                        <div className="mt-4 space-y-4 border-t border-border pt-4">
                          <div className="grid gap-3 sm:grid-cols-3">
                            <div className="space-y-1">
                              <label className="text-xs font-medium text-foreground">
                                Urgency Level
                              </label>
                              <select
                                aria-label="Urgency Level"
                                value={rule.outcome}
                                onChange={(event) =>
                                  handleUpdateRule(index, {
                                    ...rule,
                                    outcome: event.target
                                      .value as SafetyOutcome,
                                  })
                                }
                                className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
                              >
                                <option value="emergency">
                                  Emergency (1990 / Nearest ETU)
                                </option>
                                <option value="urgent_same_day">
                                  Same-Day Urgent Care
                                </option>
                              </select>
                            </div>

                            <div className="space-y-1">
                              <label className="text-xs font-medium text-foreground">
                                Clinical Category
                              </label>
                              <Input
                                aria-label="Clinical Category"
                                value={formatCategoryLabel(
                                  rule.clinical_category,
                                )}
                                onChange={(event) =>
                                  handleUpdateRule(index, {
                                    ...rule,
                                    clinical_category: normalizeCategoryForSave(
                                      event.target.value,
                                    ),
                                  })
                                }
                              />
                            </div>

                            <div className="space-y-1">
                              <label className="text-xs font-medium text-foreground">
                                Priority (1–1000)
                              </label>
                              <Input
                                aria-label="Priority"
                                type="number"
                                min={1}
                                max={1000}
                                value={rule.priority}
                                onChange={(event) =>
                                  handleUpdateRule(index, {
                                    ...rule,
                                    priority: Math.max(
                                      1,
                                      Math.min(
                                        1000,
                                        Number(event.target.value) || 1,
                                      ),
                                    ),
                                  })
                                }
                              />
                            </div>
                          </div>

                          <div className="grid gap-3 sm:grid-cols-2">
                            <div className="space-y-1">
                              <label className="text-xs font-medium text-foreground">
                                Checked Against
                              </label>
                              <select
                                aria-label="Checked Against"
                                value={rule.applies_to}
                                onChange={(event) =>
                                  handleUpdateRule(index, {
                                    ...rule,
                                    applies_to: event.target
                                      .value as RulePassScope,
                                  })
                                }
                                className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
                              >
                                <option value="both">
                                  Patient messages &amp; health summary
                                </option>
                                <option value="pass1_lexical">
                                  Patient messages only
                                </option>
                                <option value="pass2_structured">
                                  Health summary only
                                </option>
                              </select>
                            </div>

                            <div className="space-y-1">
                              <label className="text-xs font-medium text-foreground">
                                Emergency Guidance Message
                              </label>
                              <select
                                aria-label="Emergency Guidance Message"
                                value={rule.copy_slot ?? ''}
                                onChange={(event) =>
                                  handleUpdateRule(index, {
                                    ...rule,
                                    copy_slot: event.target.value
                                      ? (event.target.value as CopySlotName)
                                      : null,
                                  })
                                }
                                className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
                              >
                                <option value="">
                                  Default for urgency level
                                </option>
                                <option value="emergency_default">
                                  Emergency Guidance (1990 / Nearest ETU)
                                </option>
                                <option value="emergency_self_harm">
                                  Mental Health Crisis Guidance (1926 &amp;
                                  1990)
                                </option>
                                <option value="urgent_same_day_banner">
                                  Same-Day Urgent Care Notice
                                </option>
                              </select>
                            </div>
                          </div>

                          {isSimplePredicate ? (
                            <>
                              <div className="space-y-1">
                                <label className="text-xs font-medium text-foreground">
                                  Patient Warning Phrases (comma-separated)
                                </label>
                                <Textarea
                                  aria-label="Patient Warning Phrases"
                                  rows={2}
                                  value={fields.phrases.join(', ')}
                                  onChange={(event) =>
                                    updateRuleFields({
                                      phrases: splitCommaList(
                                        event.target.value,
                                      ),
                                    })
                                  }
                                />
                              </div>

                              <div className="space-y-1">
                                <label className="text-xs font-medium text-foreground">
                                  Health Summary Symptoms (comma-separated)
                                </label>
                                <Input
                                  aria-label="Health Summary Symptoms"
                                  value={formatSymptomTagsForInput(
                                    fields.symptomTags,
                                  )}
                                  onChange={(event) =>
                                    updateRuleFields({
                                      symptomTags: splitSymptomTagsInput(
                                        event.target.value,
                                      ),
                                    })
                                  }
                                />
                              </div>

                              <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-5">
                                <div className="space-y-1">
                                  <label className="text-xs font-medium text-foreground">
                                    Age Group
                                  </label>
                                  <select
                                    aria-label="Age Group"
                                    value={fields.ageBand}
                                    onChange={(event) =>
                                      updateRuleFields({
                                        ageBand: event.target.value as AgeBand,
                                      })
                                    }
                                    className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                                  >
                                    {Object.entries(AGE_BAND_LABELS).map(
                                      ([val, label]) => (
                                        <option key={val} value={val}>
                                          {label}
                                        </option>
                                      ),
                                    )}
                                  </select>
                                </div>

                                <div className="space-y-1">
                                  <label className="text-xs font-medium text-foreground">
                                    Pregnancy
                                  </label>
                                  <select
                                    aria-label="Pregnancy"
                                    value={fields.pregnancyStatus}
                                    onChange={(event) =>
                                      updateRuleFields({
                                        pregnancyStatus: event.target
                                          .value as PregnancyStatus,
                                      })
                                    }
                                    className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                                  >
                                    {Object.entries(PREGNANCY_LABELS).map(
                                      ([val, label]) => (
                                        <option key={val} value={val}>
                                          {label}
                                        </option>
                                      ),
                                    )}
                                  </select>
                                </div>

                                <div className="space-y-1">
                                  <label className="text-xs font-medium text-foreground">
                                    Severity
                                  </label>
                                  <select
                                    aria-label="Severity"
                                    value={fields.severity}
                                    onChange={(event) =>
                                      updateRuleFields({
                                        severity: event.target
                                          .value as SeverityLevel,
                                      })
                                    }
                                    className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                                  >
                                    {Object.entries(SEVERITY_LABELS).map(
                                      ([val, label]) => (
                                        <option key={val} value={val}>
                                          {label}
                                        </option>
                                      ),
                                    )}
                                  </select>
                                </div>

                                <div className="space-y-1">
                                  <label className="text-xs font-medium text-foreground">
                                    Onset
                                  </label>
                                  <select
                                    aria-label="Onset"
                                    value={fields.onset}
                                    onChange={(event) =>
                                      updateRuleFields({
                                        onset: event.target.value as OnsetType,
                                      })
                                    }
                                    className="h-9 w-full rounded-md border border-input bg-background px-2 text-xs"
                                  >
                                    {Object.entries(ONSET_LABELS).map(
                                      ([val, label]) => (
                                        <option key={val} value={val}>
                                          {label}
                                        </option>
                                      ),
                                    )}
                                  </select>
                                </div>

                                <div className="space-y-1">
                                  <label className="text-xs font-medium text-foreground">
                                    Min Duration (hrs)
                                  </label>
                                  <Input
                                    aria-label="Minimum Duration Hours"
                                    type="number"
                                    min={0}
                                    placeholder="Any"
                                    value={fields.minDurationHours ?? ''}
                                    onChange={(event) => {
                                      const raw = event.target.value.trim()
                                      const parsed =
                                        raw === '' ? null : Number(raw)
                                      updateRuleFields({
                                        minDurationHours:
                                          parsed !== null &&
                                          !Number.isNaN(parsed)
                                            ? parsed
                                            : null,
                                      })
                                    }}
                                  />
                                </div>
                              </div>
                            </>
                          ) : (
                            <div className="space-y-2 rounded-md border border-amber-200 bg-amber-50/60 p-3 text-xs text-amber-950">
                              <p className="font-semibold">
                                Multi-Branch Clinical Condition (Protected)
                              </p>
                              <p className="text-amber-900">
                                {formatPredicatePlainEnglish(rule.predicate)}
                              </p>
                              <p className="text-amber-900">
                                This rule combines multiple clinical branches.
                                Its exact condition logic is preserved
                                automatically when you update the settings
                                above.
                              </p>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            ) : null}

            {section === 'mappings' ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <p className="text-xs text-muted-foreground">
                    Map common patient symptom phrases to the 19 canonical
                    medical specialties.
                  </p>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={handleAddMapping}
                  >
                    <Plus className="mr-1.5 size-3.5" aria-hidden="true" />
                    Add Specialty Mapping
                  </Button>
                </div>

                {mappings.map((mapping, index) => {
                  const isEditing = editingMappingIndex === index
                  return (
                    <div
                      key={mapping.mapping_id}
                      className="rounded-lg border border-border p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-medium text-foreground">
                            {formatSpecialtyName(
                              mapping.specialty_code,
                              specialtyNameByCode,
                            )}
                          </span>
                          <Badge variant="outline">
                            {formatMappingWeightLabel(mapping.weight)}
                          </Badge>
                        </div>

                        <div className="flex items-center gap-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              setEditingMappingIndex(isEditing ? null : index)
                            }
                          >
                            {isEditing ? 'Done Editing' : 'Edit Mapping'}
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            aria-label={`Remove ${formatSpecialtyName(mapping.specialty_code, specialtyNameByCode)} mapping`}
                            onClick={() => handleRemoveMapping(index)}
                            disabled={mappings.length <= 1}
                          >
                            <Trash2 className="size-3.5 text-muted-foreground" />
                          </Button>
                        </div>
                      </div>

                      {!isEditing ? (
                        <p className="mt-2 text-xs text-muted-foreground">
                          Phrases: {mapping.phrases.join(', ')}
                        </p>
                      ) : (
                        <div className="mt-4 space-y-3 border-t border-border pt-4">
                          <div className="grid gap-3 sm:grid-cols-2">
                            <div className="space-y-1">
                              <label className="text-xs font-medium text-foreground">
                                Specialty
                              </label>
                              <select
                                aria-label="Specialty"
                                value={mapping.specialty_code}
                                onChange={(event) =>
                                  handleUpdateMapping(index, {
                                    ...mapping,
                                    specialty_code: event.target.value,
                                  })
                                }
                                className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
                              >
                                {effectiveSpecialties.map((spec) => (
                                  <option key={spec.code} value={spec.code}>
                                    {spec.name}
                                  </option>
                                ))}
                              </select>
                            </div>

                            <div className="space-y-1">
                              <label className="text-xs font-medium text-foreground">
                                Match Priority
                              </label>
                              <select
                                aria-label="Match Priority"
                                value={mapping.weight}
                                onChange={(event) =>
                                  handleUpdateMapping(index, {
                                    ...mapping,
                                    weight: event.target.value as MappingWeight,
                                  })
                                }
                                className="h-9 w-full rounded-md border border-input bg-background px-2.5 text-sm"
                              >
                                <option value="primary">
                                  Primary specialty
                                </option>
                                <option value="secondary">
                                  Secondary specialty
                                </option>
                              </select>
                            </div>
                          </div>

                          <div className="space-y-1">
                            <label className="text-xs font-medium text-foreground">
                              Patient Symptom Phrases (comma-separated)
                            </label>
                            <Textarea
                              aria-label="Patient Symptom Phrases"
                              rows={2}
                              value={mapping.phrases.join(', ')}
                              onChange={(event) =>
                                handleUpdateMapping(index, {
                                  ...mapping,
                                  phrases: splitCommaList(event.target.value),
                                })
                              }
                            />
                          </div>

                          <div className="space-y-1">
                            <label className="text-xs font-medium text-foreground">
                              Health Summary Symptoms (comma-separated)
                            </label>
                            <Input
                              aria-label="Mapping Health Summary Symptoms"
                              value={formatSymptomTagsForInput(
                                mapping.symptom_tags,
                              )}
                              onChange={(event) =>
                                handleUpdateMapping(index, {
                                  ...mapping,
                                  symptom_tags: splitSymptomTagsInput(
                                    event.target.value,
                                  ),
                                })
                              }
                            />
                          </div>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            ) : null}

            {section === 'copy' ? (
              <div className="space-y-4">
                <p className="text-xs text-muted-foreground">
                  Edit the 5 clinician-reviewed messages shown to patients
                  across Sri Lanka. Keep wording clear, calm, and in plain
                  English.
                </p>

                {COPY_SLOT_ORDER.map((slot) => (
                  <div key={slot} className="space-y-1.5">
                    <label
                      htmlFor={`copy-slot-${slot}`}
                      className="text-sm font-medium text-foreground"
                    >
                      {COPY_SLOT_META[slot].label}
                    </label>
                    <p className="text-xs text-muted-foreground">
                      {COPY_SLOT_META[slot].description}
                    </p>
                    <Textarea
                      id={`copy-slot-${slot}`}
                      rows={3}
                      value={copySlots[slot]}
                      onChange={(event) =>
                        setCopySlots((prev) => ({
                          ...prev,
                          [slot]: event.target.value,
                        }))
                      }
                      required
                    />
                  </div>
                ))}
              </div>
            ) : null}
          </div>

          <DialogFooter className="border-t border-border px-6 py-4">
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={isSaving}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={isSaving}>
              {isSaving ? 'Saving Draft...' : 'Save New Draft'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
