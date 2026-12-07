import { describe, expect, it } from 'vitest'

import {
  buildPredicateFromStructuredFields,
  computeRulesetDiff,
  extractStructuredRuleFields,
  formatPredicatePlainEnglish,
  getLifecyclePermissions,
  isSimpleStructuredPredicate,
} from './ruleset-model'
import type { ClinicalRulesetPayload, ClinicalRulesetRecord } from './types'

function makePayload(
  overrides?: Partial<ClinicalRulesetPayload>,
): ClinicalRulesetPayload {
  return {
    version: '1.0.0',
    red_flag_rules: [
      {
        rule_id: 'emg_cardiac_chest_pain',
        outcome: 'emergency',
        applies_to: 'both',
        priority: 950,
        clinical_category: 'cardiac_emergency',
        predicate: {
          any_of: [
            { phrase_any: ['chest pain', 'chest tightness'] },
            { field_in: { field: 'symptoms', values: ['chest_pain'] } },
          ],
        },
      },
    ],
    symptom_specialty_mappings: [
      {
        mapping_id: 'map_cardio_palpitations',
        specialty_code: 'cardiology',
        weight: 'primary',
        phrases: ['palpitations', 'irregular heartbeat'],
        symptom_tags: ['palpitations'],
      },
    ],
    clinical_copy: {
      emergency_default:
        'Please call 1990 (Suwa Seriya) immediately or go to the nearest Emergency Treatment Unit (ETU).',
      emergency_self_harm:
        'Please call 1926 (National Mental Health Helpline) or 1990 (Suwa Seriya) right away.',
      urgent_same_day_banner:
        'Please visit a nearby OPD, ETU, or General Physician today.',
      prose_guardrail_fallback:
        'MediBridge AI does not provide medical diagnoses. Please consult a qualified doctor.',
      unreviewed_dev_notice:
        'Preview guidance — these safety and specialty rules have not yet been reviewed by a doctor.',
    },
    ...overrides,
  }
}

function makeRecord(
  overrides?: Partial<ClinicalRulesetRecord>,
): ClinicalRulesetRecord {
  return {
    id: 'ruleset-1',
    version: '1.0.0',
    status: 'draft',
    isActive: false,
    contentSha256: 'abc123',
    payload: makePayload(),
    createdBy: 'reviewer-1',
    approvedBy: null,
    changeSummary: 'Initial draft',
    createdAt: '2026-12-07T08:00:00Z',
    updatedAt: '2026-12-07T08:00:00Z',
    submittedAt: null,
    approvedAt: null,
    activatedAt: null,
    archivedAt: null,
    ...overrides,
  }
}

describe('ruleset-model', () => {
  it('formats compound predicates into plain English without raw DSL keys', () => {
    const summary = formatPredicatePlainEnglish({
      all_of: [
        { field_eq: { field: 'is_pregnant', value: true } },
        {
          any_of: [
            { phrase_any: ['heavy vaginal bleeding', 'severe abdominal pain'] },
            { field_gte: { field: 'duration_hours', value: 72 } },
          ],
        },
      ],
    })

    expect(summary).toContain('Pregnant')
    expect(summary).toContain('heavy vaginal bleeding')
    expect(summary).toContain('72 hours')
    expect(summary).not.toMatch(/all_of|any_of|field_eq|phrase_any|field_gte/)
  })

  it('round-trips structured rule editor fields into a valid typed predicate tree', () => {
    const predicate = buildPredicateFromStructuredFields({
      phrases: ['high fever', 'persistent vomiting'],
      symptomTags: ['high_fever'],
      ageBand: 'infant_under_1',
      pregnancyStatus: 'unknown',
      severity: 'severe',
      onset: 'sudden',
      minDurationHours: 48,
    })

    expect(predicate).toBeDefined()
    const extracted = extractStructuredRuleFields(predicate)
    expect(extracted.phrases).toEqual(['high fever', 'persistent vomiting'])
    expect(extracted.symptomTags).toEqual(['high_fever'])
    expect(extracted.ageBand).toBe('infant_under_1')
    expect(extracted.severity).toBe('severe')
    expect(extracted.onset).toBe('sudden')
    expect(extracted.minDurationHours).toBe(48)
    expect(isSimpleStructuredPredicate(predicate)).toBe(true)
  })

  it('identifies nested compound predicates so the editor protects their boolean logic', () => {
    const compoundObstetric = {
      any_of: [
        {
          all_of: [
            { field_eq: { field: 'is_pregnant' as const, value: true } },
            { phrase_any: ['heavy vaginal bleeding'] },
          ],
        },
        {
          all_of: [
            { phrase_any: ['pregnant'] },
            { phrase_any: ['heavy vaginal bleeding'] },
          ],
        },
      ],
    }

    expect(isSimpleStructuredPredicate(compoundObstetric)).toBe(false)
  })

  it('computes added, removed, and changed items across rules, mappings, and copy slots', () => {
    const base = makePayload({ version: '0.1.0-dev' })
    const target = makePayload({
      version: '1.0.0',
      red_flag_rules: [
        {
          ...base.red_flag_rules[0],
          priority: 980,
        },
        {
          rule_id: 'urg_dengue_warning',
          outcome: 'urgent_same_day',
          applies_to: 'both',
          priority: 800,
          clinical_category: 'dengue_warning_signs',
          predicate: { phrase_any: ['dengue warning', 'bleeding gums'] },
        },
      ],
      symptom_specialty_mappings: [],
      clinical_copy: {
        ...base.clinical_copy,
        emergency_default:
          'Updated Sri Lanka emergency guidance: call 1990 (Suwa Seriya) or go to the nearest ETU immediately.',
      },
    })

    const diff = computeRulesetDiff(base, target)

    expect(diff.rules.added.map((r) => r.rule_id)).toEqual([
      'urg_dengue_warning',
    ])
    expect(diff.rules.modified).toHaveLength(1)
    expect(diff.rules.modified[0].after.priority).toBe(980)
    expect(diff.rules.removed).toHaveLength(0)

    expect(diff.mappings.removed.map((m) => m.mapping_id)).toEqual([
      'map_cardio_palpitations',
    ])
    expect(diff.copyChanges).toHaveLength(1)
    expect(diff.copyChanges[0].slot).toBe('emergency_default')
    expect(diff.totalChanges).toBe(4)
  })

  it('enforces distinct reviewer approval and lifecycle action availability', () => {
    const draft = makeRecord({ status: 'draft', createdBy: 'reviewer-1' })
    expect(getLifecyclePermissions(draft, 'reviewer-1')).toEqual({
      canSubmit: true,
      canApprove: false,
      isSelfApprovalBlocked: false,
      canActivate: false,
    })

    const inReview = makeRecord({
      status: 'in_review',
      createdBy: 'reviewer-1',
    })
    expect(getLifecyclePermissions(inReview, 'reviewer-1')).toEqual({
      canSubmit: false,
      canApprove: false,
      isSelfApprovalBlocked: true,
      canActivate: false,
    })
    expect(getLifecyclePermissions(inReview, 'reviewer-2')).toEqual({
      canSubmit: false,
      canApprove: true,
      isSelfApprovalBlocked: false,
      canActivate: false,
    })

    const approved = makeRecord({
      status: 'approved',
      createdBy: 'reviewer-1',
      approvedBy: 'reviewer-2',
    })
    expect(getLifecyclePermissions(approved, 'reviewer-2')).toEqual({
      canSubmit: false,
      canApprove: false,
      isSelfApprovalBlocked: false,
      canActivate: true,
    })
  })
})
