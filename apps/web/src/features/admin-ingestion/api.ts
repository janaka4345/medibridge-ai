import type {
  ApproveStagedChangePayload,
  CrawlRun,
  CrawlRunStatus,
  DataSource,
  MergeStagedChangePayload,
  RejectStagedChangePayload,
  StagedChange,
  StagedChangeReviewStatus,
  TriggerCrawlRunPayload,
} from './types'
import { apiJson } from '@/lib/api-client'

function jsonRequestInit(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }
}

export async function fetchIngestionDataSources(): Promise<DataSource[]> {
  return apiJson<DataSource[]>('/api/ingestion/admin/data-sources')
}

export async function fetchCrawlRuns(params?: {
  sourceId?: string
  status?: CrawlRunStatus
  limit?: number
}): Promise<CrawlRun[]> {
  const search = new URLSearchParams()
  if (params?.sourceId) {
    search.set('source_id', params.sourceId)
  }
  if (params?.status) {
    search.set('status', params.status)
  }
  if (params?.limit) {
    search.set('limit', String(params.limit))
  }
  const qs = search.toString()
  return apiJson<CrawlRun[]>(
    qs
      ? `/api/ingestion/admin/crawl-runs?${qs}`
      : '/api/ingestion/admin/crawl-runs',
  )
}

export async function triggerCrawlRun(
  sourceId: string,
  payload: TriggerCrawlRunPayload = {},
): Promise<CrawlRun> {
  return apiJson<CrawlRun>(
    `/api/ingestion/admin/data-sources/${sourceId}/crawl-runs`,
    jsonRequestInit('POST', payload),
  )
}

export async function fetchStagedChanges(params?: {
  reviewStatus?: StagedChangeReviewStatus
  crawlRunId?: string
  sourceId?: string
  limit?: number
}): Promise<StagedChange[]> {
  const search = new URLSearchParams()
  if (params?.reviewStatus) {
    search.set('review_status', params.reviewStatus)
  }
  if (params?.crawlRunId) {
    search.set('crawl_run_id', params.crawlRunId)
  }
  if (params?.sourceId) {
    search.set('source_id', params.sourceId)
  }
  if (params?.limit) {
    search.set('limit', String(params.limit))
  }
  const qs = search.toString()
  return apiJson<StagedChange[]>(
    qs
      ? `/api/ingestion/admin/staged-changes?${qs}`
      : '/api/ingestion/admin/staged-changes',
  )
}

export async function approveStagedChange(
  changeId: string,
  payload: ApproveStagedChangePayload,
): Promise<StagedChange> {
  return apiJson<StagedChange>(
    `/api/ingestion/admin/staged-changes/${changeId}/approve`,
    jsonRequestInit('POST', payload),
  )
}

export async function mergeStagedChange(
  changeId: string,
  payload: MergeStagedChangePayload,
): Promise<StagedChange> {
  return apiJson<StagedChange>(
    `/api/ingestion/admin/staged-changes/${changeId}/merge`,
    jsonRequestInit('POST', payload),
  )
}

export async function rejectStagedChange(
  changeId: string,
  payload: RejectStagedChangePayload,
): Promise<StagedChange> {
  return apiJson<StagedChange>(
    `/api/ingestion/admin/staged-changes/${changeId}/reject`,
    jsonRequestInit('POST', payload),
  )
}
