export type LegalClearanceStatus = 'pending_review' | 'approved' | 'revoked'

export type CrawlMode = 'fixture' | 'live'

export type StagedEntityType = 'doctor_profile' | 'hospital_branch'

export type CrawlRunStatus =
  | 'queued'
  | 'running'
  | 'ingested'
  | 'reconciling'
  | 'completed'
  | 'failed'
  | 'drift_aborted'

export type StagedChangeType = 'new' | 'update' | 'duplicate_candidate'

export type StagedChangeReviewStatus =
  'pending' | 'approved' | 'merged' | 'rejected'

export interface DataSource {
  id: string
  code: string
  name: string
  spiderName: string
  entityType: StagedEntityType
  baseUrl: string
  legalClearanceStatus: LegalClearanceStatus
  legalClearanceNotes: string | null
  isEnabled: boolean
  robotsObey: boolean
  crawlDelaySec: number
  crawlMode: CrawlMode
  crawlConfig: Record<string, unknown>
  createdAt: string
  updatedAt: string
}

export interface CrawlRun {
  id: string
  sourceId: string
  status: CrawlRunStatus
  crawlMode: CrawlMode
  triggeredByUserId: string | null
  celeryTaskId: string | null
  itemsScraped: number
  itemsInvalid: number
  itemsSkippedNonDoctor: number
  itemsSuppressedOptOut: number
  itemsUnchangedHeartbeat: number
  stagedChangesCreated: number
  errorSummary: string | null
  telemetry: Record<string, unknown>
  startedAt: string | null
  finishedAt: string | null
  createdAt: string
  updatedAt: string
}

export interface DuplicateCandidate {
  doctorId: string
  canonicalName: string
  similarity: number
}

export interface DiffFieldEntry {
  before?: unknown
  after?: unknown
}

export interface StagedChange {
  id: string
  crawlRunId: string
  stagedItemId: string
  sourceId: string
  entityType: StagedEntityType
  externalSourceKey: string
  changeType: StagedChangeType
  matchedEntityId: string | null
  matchMethod: string | null
  duplicateCandidateIds: string[]
  duplicateCandidates: DuplicateCandidate[]
  proposedPayload: Record<string, unknown>
  diffFields: Partial<Record<string, DiffFieldEntry>>
  resolvedSpecialtyCodes: string[]
  unmappedSpecialtyLabels: string[]
  reviewStatus: StagedChangeReviewStatus
  reviewedByUserId: string | null
  reviewedAt: string | null
  reviewReason: string | null
  appliedEntityId: string | null
  createdAt: string
  updatedAt: string
}

export interface NewSpecialtyAliasInput {
  alias: string
  specialtyCode: string
}

export interface TriggerCrawlRunPayload {
  crawlMode?: CrawlMode | null
}

export interface ApproveStagedChangePayload {
  reason: string
  specialtyCodesOverride?: string[] | null
  newSpecialtyAliases?: NewSpecialtyAliasInput[]
}

export interface MergeStagedChangePayload {
  targetDoctorId: string
  reason: string
  newSpecialtyAliases?: NewSpecialtyAliasInput[]
}

export interface RejectStagedChangePayload {
  reason: string
}
