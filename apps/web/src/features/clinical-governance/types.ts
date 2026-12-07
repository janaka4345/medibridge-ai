export type RulesetStatus =
  'draft' | 'in_review' | 'approved' | 'active' | 'archived'

export type RulesetAuditAction =
  | 'created_draft'
  | 'submitted_for_review'
  | 'approved'
  | 'activated'
  | 'archived'
  | 'seeded_dev_draft'

export type SafetyOutcome = 'emergency' | 'urgent_same_day'

export type RulePassScope = 'pass1_lexical' | 'pass2_structured' | 'both'

export type MappingWeight = 'primary' | 'secondary'

export type AgeBand =
  | 'infant_under_1'
  | 'child_1_to_12'
  | 'adolescent_13_to_17'
  | 'adult_18_to_64'
  | 'older_adult_65_plus'
  | 'unknown'

export type SeverityLevel = 'mild' | 'moderate' | 'severe' | 'unknown'

export type OnsetType = 'sudden' | 'gradual' | 'unknown'

export type PregnancyStatus = 'true' | 'false' | 'unknown'

export type IntakeFieldName =
  | 'age_band'
  | 'severity'
  | 'onset'
  | 'duration_hours'
  | 'is_pregnant'
  | 'symptoms'

export type CopySlotName =
  | 'emergency_default'
  | 'emergency_self_harm'
  | 'urgent_same_day_banner'
  | 'prose_guardrail_fallback'
  | 'unreviewed_dev_notice'

export interface PhraseAnyPredicate {
  phrase_any: string[]
}

export interface FieldInPredicate {
  field_in: {
    field: IntakeFieldName
    values: string[]
  }
}

export interface FieldEqPredicate {
  field_eq: {
    field: IntakeFieldName
    value: string | boolean | number
  }
}

export interface FieldGtePredicate {
  field_gte: {
    field: 'duration_hours'
    value: number
  }
}

export interface FieldLtePredicate {
  field_lte: {
    field: 'duration_hours'
    value: number
  }
}

export interface AllOfPredicate {
  all_of: PredicateNode[]
}

export interface AnyOfPredicate {
  any_of: PredicateNode[]
}

export interface NotPredicate {
  not: PredicateNode
}

export type PredicateNode =
  | PhraseAnyPredicate
  | FieldInPredicate
  | FieldEqPredicate
  | FieldGtePredicate
  | FieldLtePredicate
  | AllOfPredicate
  | AnyOfPredicate
  | NotPredicate

export interface RedFlagRule {
  rule_id: string
  outcome: SafetyOutcome
  applies_to: RulePassScope
  priority: number
  clinical_category: string
  copy_slot?: CopySlotName | null
  predicate: PredicateNode
}

export interface SymptomSpecialtyMapping {
  mapping_id: string
  specialty_code: string
  specialty_id?: string | null
  weight: MappingWeight
  phrases: string[]
  symptom_tags: string[]
}

export interface ClinicalCopySlots {
  emergency_default: string
  emergency_self_harm: string
  urgent_same_day_banner: string
  prose_guardrail_fallback: string
  unreviewed_dev_notice: string
}

export interface ClinicalRulesetPayload {
  version: string
  red_flag_rules: RedFlagRule[]
  symptom_specialty_mappings: SymptomSpecialtyMapping[]
  clinical_copy: ClinicalCopySlots
}

export interface ClinicalRulesetRecord {
  id: string
  version: string
  status: RulesetStatus
  isActive: boolean
  contentSha256: string
  payload: ClinicalRulesetPayload
  createdBy: string | null
  approvedBy: string | null
  changeSummary: string | null
  createdAt: string
  updatedAt: string
  submittedAt: string | null
  approvedAt: string | null
  activatedAt: string | null
  archivedAt: string | null
}

export interface ClinicalRulesetAuditEntry {
  id: string
  rulesetId: string
  action: RulesetAuditAction
  actorUserId: string | null
  actorLabel: string | null
  fromStatus: RulesetStatus | null
  toStatus: RulesetStatus
  reason: string | null
  createdAt: string
}

export interface CreateRulesetDraftRequest {
  payload: ClinicalRulesetPayload
  changeSummary?: string | null
}

export interface RulesetTransitionRequest {
  reason?: string | null
}
