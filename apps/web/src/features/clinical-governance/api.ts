import type {
  ClinicalRulesetAuditEntry,
  ClinicalRulesetRecord,
  CreateRulesetDraftRequest,
  RulesetTransitionRequest,
} from './types'
import { apiJson } from '@/lib/api-client'

function jsonRequestInit(method: string, body?: unknown): RequestInit {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  }
}

export async function fetchClinicalRulesets(): Promise<
  ClinicalRulesetRecord[]
> {
  return apiJson<ClinicalRulesetRecord[]>('/api/safety/rulesets')
}

export async function fetchRulesetAuditLogs(
  rulesetId: string,
): Promise<ClinicalRulesetAuditEntry[]> {
  return apiJson<ClinicalRulesetAuditEntry[]>(
    `/api/safety/rulesets/${rulesetId}/audit-logs`,
  )
}

export async function createRulesetDraft(
  request: CreateRulesetDraftRequest,
): Promise<ClinicalRulesetRecord> {
  return apiJson<ClinicalRulesetRecord>(
    '/api/safety/rulesets',
    jsonRequestInit('POST', request),
  )
}

export async function submitRulesetForReview(
  rulesetId: string,
  request?: RulesetTransitionRequest,
): Promise<ClinicalRulesetRecord> {
  return apiJson<ClinicalRulesetRecord>(
    `/api/safety/rulesets/${rulesetId}/submit`,
    jsonRequestInit('POST', request ?? {}),
  )
}

export async function approveRuleset(
  rulesetId: string,
  request?: RulesetTransitionRequest,
): Promise<ClinicalRulesetRecord> {
  return apiJson<ClinicalRulesetRecord>(
    `/api/safety/rulesets/${rulesetId}/approve`,
    jsonRequestInit('POST', request ?? {}),
  )
}

export async function activateRuleset(
  rulesetId: string,
  request?: RulesetTransitionRequest,
): Promise<ClinicalRulesetRecord> {
  return apiJson<ClinicalRulesetRecord>(
    `/api/safety/rulesets/${rulesetId}/activate`,
    jsonRequestInit('POST', request ?? {}),
  )
}
