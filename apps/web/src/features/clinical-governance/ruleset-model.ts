import type {
  AgeBand,
  ClinicalRulesetPayload,
  ClinicalRulesetRecord,
  CopySlotName,
  MappingWeight,
  OnsetType,
  PredicateNode,
  PregnancyStatus,
  RedFlagRule,
  RulePassScope,
  RulesetAuditAction,
  RulesetStatus,
  SafetyOutcome,
  SeverityLevel,
  SymptomSpecialtyMapping,
} from './types'

export const COPY_SLOT_META: Record<
  CopySlotName,
  { label: string; description: string }
> = {
  emergency_default: {
    label: 'Emergency Guidance (1990 / Nearest ETU)',
    description:
      'Shown immediately when emergency warning signs are detected so patients call 1990 (Suwa Seriya) or visit the nearest ETU.',
  },
  emergency_self_harm: {
    label: 'Mental Health Crisis Guidance (1926 & 1990)',
    description:
      'Shown for self-harm or crisis warning signs, surfacing the 1926 National Mental Health Helpline alongside 1990 and the nearest ETU.',
  },
  urgent_same_day_banner: {
    label: 'Same-Day Urgent Care Notice',
    description:
      'Displayed as an urgent banner advising a same-day OPD, ETU, or General Physician visit while still allowing doctor browsing.',
  },
  prose_guardrail_fallback: {
    label: 'Standard Safety Reminder',
    description:
      'Safe non-diagnostic message shown alongside doctor results whenever automated summary text is replaced for patient safety.',
  },
  unreviewed_dev_notice: {
    label: 'Unreviewed Preview Notice',
    description:
      'Watermark notice shown only in test environments when unreviewed draft guidance is active.',
  },
}

export const COPY_SLOT_ORDER: CopySlotName[] = [
  'emergency_default',
  'emergency_self_harm',
  'urgent_same_day_banner',
  'prose_guardrail_fallback',
  'unreviewed_dev_notice',
]

export const CANONICAL_SPECIALTY_FALLBACKS: ReadonlyArray<{
  code: string
  name: string
}> = [
  { code: 'general_medicine', name: 'General Medicine' },
  { code: 'cardiology', name: 'Cardiology' },
  { code: 'dermatology', name: 'Dermatology' },
  { code: 'ent', name: 'ENT (Ear, Nose & Throat)' },
  { code: 'gastroenterology', name: 'Gastroenterology' },
  { code: 'general_surgery', name: 'General Surgery' },
  { code: 'neurology', name: 'Neurology' },
  { code: 'obstetrics_gynaecology', name: 'Obstetrics & Gynaecology' },
  { code: 'ophthalmology', name: 'Ophthalmology' },
  { code: 'orthopaedics', name: 'Orthopaedics' },
  { code: 'paediatrics', name: 'Paediatrics' },
  { code: 'psychiatry', name: 'Psychiatry' },
  { code: 'pulmonology', name: 'Pulmonology' },
  { code: 'urology', name: 'Urology' },
  { code: 'endocrinology', name: 'Endocrinology' },
  { code: 'nephrology', name: 'Nephrology' },
  { code: 'rheumatology', name: 'Rheumatology' },
  { code: 'oncology', name: 'Oncology' },
  { code: 'dental_surgery', name: 'Dental Surgery' },
]

export const AGE_BAND_LABELS: Record<AgeBand, string> = {
  infant_under_1: 'Infant (under 1 year)',
  child_1_to_12: 'Child (1 to 12 years)',
  adolescent_13_to_17: 'Adolescent (13 to 17 years)',
  adult_18_to_64: 'Adult (18 to 64 years)',
  older_adult_65_plus: 'Older adult (65+ years)',
  unknown: 'Any age group',
}

export const SEVERITY_LABELS: Record<SeverityLevel, string> = {
  mild: 'Mild',
  moderate: 'Moderate',
  severe: 'Severe',
  unknown: 'Any severity',
}

export const ONSET_LABELS: Record<OnsetType, string> = {
  sudden: 'Sudden onset',
  gradual: 'Gradual onset',
  unknown: 'Any onset',
}

export const PREGNANCY_LABELS: Record<PregnancyStatus, string> = {
  true: 'Pregnant',
  false: 'Not pregnant',
  unknown: 'Any pregnancy status',
}

export const RULESET_STATUS_META: Record<
  RulesetStatus,
  { label: string; badgeClass: string }
> = {
  draft: {
    label: 'Draft',
    badgeClass: 'border-slate-200 bg-slate-100 text-slate-700',
  },
  in_review: {
    label: 'In Review',
    badgeClass: 'border-amber-200 bg-amber-50 text-amber-800',
  },
  approved: {
    label: 'Approved',
    badgeClass: 'border-sky-200 bg-sky-50 text-sky-800',
  },
  active: {
    label: 'Live',
    badgeClass: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  },
  archived: {
    label: 'Archived',
    badgeClass: 'border-zinc-200 bg-zinc-100 text-zinc-600',
  },
}

export function formatRulesetStatusLabel(status: RulesetStatus): string {
  return RULESET_STATUS_META[status].label
}

export function getRulesetStatusBadgeClass(status: RulesetStatus): string {
  return RULESET_STATUS_META[status].badgeClass
}

export function formatOutcomeLabel(outcome: SafetyOutcome): string {
  return outcome === 'emergency'
    ? 'Emergency (1990 / Nearest ETU)'
    : 'Same-Day Urgent Care'
}

export function formatPassScopeLabel(scope: RulePassScope): string {
  switch (scope) {
    case 'both':
      return 'Patient messages & health summary'
    case 'pass1_lexical':
      return 'Patient messages only'
    case 'pass2_structured':
      return 'Health summary only'
  }
}

export function formatMappingWeightLabel(weight: MappingWeight): string {
  return weight === 'primary' ? 'Primary specialty' : 'Secondary specialty'
}

export function formatAuditActionLabel(action: RulesetAuditAction): string {
  switch (action) {
    case 'created_draft':
      return 'Draft Created'
    case 'submitted_for_review':
      return 'Submitted for Review'
    case 'approved':
      return 'Approved by Reviewer'
    case 'activated':
      return 'Made Live'
    case 'archived':
      return 'Archived'
    case 'seeded_dev_draft':
      return 'Preview Draft Seeded'
  }
}

export function formatCategoryLabel(raw: string): string {
  return raw.replace(/[_-]+/g, ' ').replace(/\b\w/g, (ch) => ch.toUpperCase())
}

export function formatSpecialtyName(
  code: string,
  specialtyNameByCode?: ReadonlyMap<string, string>,
): string {
  const fromCatalog = specialtyNameByCode?.get(code)
  if (fromCatalog) return fromCatalog
  const fallback = CANONICAL_SPECIALTY_FALLBACKS.find((s) => s.code === code)
  return fallback ? fallback.name : formatCategoryLabel(code)
}

function formatFieldEq(
  field: string,
  value: string | boolean | number,
): string {
  if (field === 'is_pregnant') {
    if (value === true || value === 'true') return 'Pregnant'
    if (value === false || value === 'false') return 'Not pregnant'
  }
  if (field === 'age_band' && typeof value === 'string') {
    const label = (AGE_BAND_LABELS as Record<string, string | undefined>)[value]
    return label ?? formatCategoryLabel(value)
  }
  if (field === 'severity' && typeof value === 'string') {
    const label = (SEVERITY_LABELS as Record<string, string | undefined>)[value]
    return `Severity is ${label ?? value}`
  }
  if (field === 'onset' && typeof value === 'string') {
    const label = (ONSET_LABELS as Record<string, string | undefined>)[value]
    return label ?? formatCategoryLabel(value)
  }
  if (field === 'duration_hours') {
    return `Duration is ${value} hours`
  }
  return `${formatCategoryLabel(field)} is ${String(value)}`
}

export function formatPredicatePlainEnglish(node: PredicateNode): string {
  if ('phrase_any' in node) {
    const quoted = node.phrase_any.map((p) => `"${p}"`).join(', ')
    return `Patient mentions: ${quoted}`
  }
  if ('field_in' in node) {
    const fieldLabel =
      node.field_in.field === 'symptoms'
        ? 'Health summary symptoms'
        : formatCategoryLabel(node.field_in.field)
    const values = node.field_in.values
      .map((v) => v.replace(/_/g, ' '))
      .join(', ')
    return `${fieldLabel} includes: ${values}`
  }
  if ('field_eq' in node) {
    return formatFieldEq(node.field_eq.field, node.field_eq.value)
  }
  if ('field_gte' in node) {
    return `Duration is at least ${node.field_gte.value} hours`
  }
  if ('field_lte' in node) {
    return `Duration is at most ${node.field_lte.value} hours`
  }
  if ('all_of' in node) {
    return node.all_of
      .map((child) => formatPredicatePlainEnglish(child))
      .join(' AND ')
  }
  if ('any_of' in node) {
    return node.any_of
      .map((child) => formatPredicatePlainEnglish(child))
      .join(' OR ')
  }
  if ('not' in node) {
    return `Does not match (${formatPredicatePlainEnglish(node.not)})`
  }
  return 'Custom clinical condition'
}

export function isSimpleStructuredPredicate(predicate: PredicateNode): boolean {
  const isSimpleMatchLeaf = (node: PredicateNode): boolean =>
    'phrase_any' in node ||
    ('field_in' in node && node.field_in.field === 'symptoms')

  const isSimpleContextLeaf = (node: PredicateNode): boolean =>
    'field_eq' in node || 'field_gte' in node

  if (isSimpleMatchLeaf(predicate) || isSimpleContextLeaf(predicate)) {
    return true
  }

  if ('any_of' in predicate) {
    return predicate.any_of.every(isSimpleMatchLeaf)
  }

  if ('all_of' in predicate) {
    let matchGroupCount = 0
    for (const child of predicate.all_of) {
      if (isSimpleContextLeaf(child)) continue
      if (isSimpleMatchLeaf(child)) {
        matchGroupCount += 1
        continue
      }
      if ('any_of' in child && child.any_of.every(isSimpleMatchLeaf)) {
        matchGroupCount += 1
        continue
      }
      return false
    }
    return matchGroupCount <= 1
  }

  return false
}

export interface StructuredRuleFields {
  phrases: string[]
  symptomTags: string[]
  ageBand: AgeBand
  pregnancyStatus: PregnancyStatus
  severity: SeverityLevel
  onset: OnsetType
  minDurationHours: number | null
}

export function extractStructuredRuleFields(
  predicate: PredicateNode,
): StructuredRuleFields {
  const phrases: string[] = []
  const symptomTags: string[] = []
  let ageBand: AgeBand = 'unknown'
  let pregnancyStatus: PregnancyStatus = 'unknown'
  let severity: SeverityLevel = 'unknown'
  let onset: OnsetType = 'unknown'
  let minDurationHours: number | null = null

  const visit = (node: PredicateNode) => {
    if ('phrase_any' in node) {
      for (const p of node.phrase_any) {
        if (!phrases.includes(p)) phrases.push(p)
      }
      return
    }
    if ('field_in' in node) {
      if (node.field_in.field === 'symptoms') {
        for (const v of node.field_in.values) {
          if (!symptomTags.includes(v)) symptomTags.push(v)
        }
      }
      return
    }
    if ('field_eq' in node) {
      const { field, value } = node.field_eq
      if (field === 'age_band' && typeof value === 'string') {
        ageBand = value as AgeBand
      } else if (field === 'is_pregnant') {
        if (value === true || value === 'true') pregnancyStatus = 'true'
        else if (value === false || value === 'false') pregnancyStatus = 'false'
      } else if (field === 'severity' && typeof value === 'string') {
        severity = value as SeverityLevel
      } else if (field === 'onset' && typeof value === 'string') {
        onset = value as OnsetType
      }
      return
    }
    if ('field_gte' in node) {
      minDurationHours = node.field_gte.value
      return
    }
    if ('all_of' in node) {
      node.all_of.forEach(visit)
      return
    }
    if ('any_of' in node) {
      node.any_of.forEach(visit)
      return
    }
    if ('not' in node) {
      visit(node.not)
    }
  }

  visit(predicate)
  return {
    phrases,
    symptomTags,
    ageBand,
    pregnancyStatus,
    severity,
    onset,
    minDurationHours,
  }
}

export function buildPredicateFromStructuredFields(
  fields: StructuredRuleFields,
): PredicateNode {
  const cleanPhrases = fields.phrases
    .map((p) => p.trim().toLowerCase())
    .filter(Boolean)
  const cleanTags = fields.symptomTags
    .map((t) => t.trim().toLowerCase())
    .filter(Boolean)

  const matchBranches: PredicateNode[] = []
  if (cleanPhrases.length > 0) {
    matchBranches.push({ phrase_any: cleanPhrases })
  }
  if (cleanTags.length > 0) {
    matchBranches.push({
      field_in: { field: 'symptoms', values: cleanTags },
    })
  }

  const contextClauses: PredicateNode[] = []
  if (fields.ageBand !== 'unknown') {
    contextClauses.push({
      field_eq: { field: 'age_band', value: fields.ageBand },
    })
  }
  if (fields.pregnancyStatus !== 'unknown') {
    contextClauses.push({
      field_eq: {
        field: 'is_pregnant',
        value: fields.pregnancyStatus === 'true',
      },
    })
  }
  if (fields.severity !== 'unknown') {
    contextClauses.push({
      field_eq: { field: 'severity', value: fields.severity },
    })
  }
  if (fields.onset !== 'unknown') {
    contextClauses.push({
      field_eq: { field: 'onset', value: fields.onset },
    })
  }
  if (fields.minDurationHours !== null && fields.minDurationHours >= 0) {
    contextClauses.push({
      field_gte: { field: 'duration_hours', value: fields.minDurationHours },
    })
  }

  const matchNode: PredicateNode | null =
    matchBranches.length === 0
      ? null
      : matchBranches.length === 1
        ? matchBranches[0]
        : { any_of: matchBranches }

  if (contextClauses.length === 0 && matchNode) {
    return matchNode
  }

  const allClauses = matchNode ? [...contextClauses, matchNode] : contextClauses
  if (allClauses.length === 1) {
    return allClauses[0]
  }
  if (allClauses.length > 1) {
    return { all_of: allClauses }
  }
  return { phrase_any: ['emergency warning sign'] }
}

export interface ModifiedItem<T> {
  before: T
  after: T
}

export interface CopySlotDiff {
  slot: CopySlotName
  before: string
  after: string
}

export interface RulesetDiff {
  rules: {
    added: RedFlagRule[]
    removed: RedFlagRule[]
    modified: Array<ModifiedItem<RedFlagRule>>
  }
  mappings: {
    added: SymptomSpecialtyMapping[]
    removed: SymptomSpecialtyMapping[]
    modified: Array<ModifiedItem<SymptomSpecialtyMapping>>
  }
  copyChanges: CopySlotDiff[]
  totalChanges: number
}

function stableStringify(value: unknown): string {
  if (value === null || typeof value !== 'object') {
    return JSON.stringify(value)
  }
  if (Array.isArray(value)) {
    return `[${value.map(stableStringify).join(',')}]`
  }
  const entries = Object.entries(value as Record<string, unknown>).sort(
    ([a], [b]) => a.localeCompare(b),
  )
  return `{${entries
    .map(([k, v]) => `${JSON.stringify(k)}:${stableStringify(v)}`)
    .join(',')}}`
}

function diffById<T>(
  baseItems: ReadonlyArray<T>,
  targetItems: ReadonlyArray<T>,
  getId: (item: T) => string,
  normalize: (item: T) => unknown = (item) => item,
): {
  added: T[]
  removed: T[]
  modified: Array<ModifiedItem<T>>
} {
  const baseMap = new Map(baseItems.map((item) => [getId(item), item]))
  const targetMap = new Map(targetItems.map((item) => [getId(item), item]))

  const added: T[] = []
  const removed: T[] = []
  const modified: Array<ModifiedItem<T>> = []

  for (const [id, item] of targetMap) {
    const prev = baseMap.get(id)
    if (!prev) {
      added.push(item)
    } else if (
      stableStringify(normalize(prev)) !== stableStringify(normalize(item))
    ) {
      modified.push({ before: prev, after: item })
    }
  }
  for (const [id, item] of baseMap) {
    if (!targetMap.has(id)) {
      removed.push(item)
    }
  }

  return { added, removed, modified }
}

export function computeRulesetDiff(
  base: ClinicalRulesetPayload,
  target: ClinicalRulesetPayload,
): RulesetDiff {
  const rulesDiff = diffById(
    base.red_flag_rules,
    target.red_flag_rules,
    (r) => r.rule_id,
  )

  const mappingsDiff = diffById(
    base.symptom_specialty_mappings,
    target.symptom_specialty_mappings,
    (m) => m.mapping_id,
    (m) => ({
      mapping_id: m.mapping_id,
      specialty_code: m.specialty_code,
      weight: m.weight,
      phrases: m.phrases,
      symptom_tags: m.symptom_tags,
    }),
  )

  const copyChanges: CopySlotDiff[] = []
  for (const slot of COPY_SLOT_ORDER) {
    const before = base.clinical_copy[slot]
    const after = target.clinical_copy[slot]
    if (before !== after) {
      copyChanges.push({ slot, before, after })
    }
  }

  const totalChanges =
    rulesDiff.added.length +
    rulesDiff.removed.length +
    rulesDiff.modified.length +
    mappingsDiff.added.length +
    mappingsDiff.removed.length +
    mappingsDiff.modified.length +
    copyChanges.length

  return {
    rules: rulesDiff,
    mappings: mappingsDiff,
    copyChanges,
    totalChanges,
  }
}

export interface LifecyclePermissions {
  canSubmit: boolean
  canApprove: boolean
  isSelfApprovalBlocked: boolean
  canActivate: boolean
}

export function getLifecyclePermissions(
  ruleset: ClinicalRulesetRecord | null | undefined,
  currentUserId: string | null | undefined,
): LifecyclePermissions {
  if (!ruleset) {
    return {
      canSubmit: false,
      canApprove: false,
      isSelfApprovalBlocked: false,
      canActivate: false,
    }
  }

  const isSameAuthor =
    Boolean(ruleset.createdBy) &&
    Boolean(currentUserId) &&
    ruleset.createdBy === currentUserId

  const canSubmit = ruleset.status === 'draft'
  const isSelfApprovalBlocked = ruleset.status === 'in_review' && isSameAuthor
  const canApprove = ruleset.status === 'in_review' && !isSameAuthor
  const canActivate = ruleset.status === 'approved'

  return {
    canSubmit,
    canApprove,
    isSelfApprovalBlocked,
    canActivate,
  }
}

export function suggestNextVersion(existingVersions: string[]): string {
  const existing = new Set(existingVersions)
  for (let minor = 1; minor < 100; minor += 1) {
    const candidate = `1.${minor}.0`
    if (!existing.has(candidate)) {
      return candidate
    }
  }
  return `1.0.${Date.now()}`
}

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) return '—'
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return value
  return new Intl.DateTimeFormat('en-GB', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(parsed)
}
