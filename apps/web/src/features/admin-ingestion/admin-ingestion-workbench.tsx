import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Tag,
} from 'lucide-react'
import { useState } from 'react'

import {
  approveStagedChange,
  fetchCrawlRuns,
  fetchIngestionDataSources,
  fetchStagedChanges,
  mergeStagedChange,
  rejectStagedChange,
  triggerCrawlRun,
} from './api'
import { CrawlHistoryTab } from './crawl-history-tab'
import { DataSourcesTab } from './data-sources-tab'
import {
  ACTIVE_CRAWL_STATUSES,
  formatReviewStatusLabel,
  getStagedChangeDisplayName,
  getStagedChangeSpecialtySummary,
  getStagedChangeSummaryLine,
} from './diff-model'
import { StagedChangeCard } from './staged-change-card'
import type {
  ApproveStagedChangePayload,
  CrawlRun,
  DataSource,
  MergeStagedChangePayload,
  RejectStagedChangePayload,
  StagedChange,
} from './types'
import { Spinner } from '@/components/ui/spinner'
import { fetchSpecialties } from '@/features/directory/api'
import type { Specialty } from '@/features/directory/types'
import { ApiError } from '@/lib/api-client'

type WorkbenchTab = 'pending' | 'sources' | 'history'
type QueueFilter = 'all' | 'new' | 'update' | 'duplicate' | 'unmapped'

function formatApiError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message
  }
  if (error instanceof Error) {
    return error.message
  }
  return 'Something went wrong while contacting the directory service.'
}

export function AdminIngestionWorkbench() {
  const queryClient = useQueryClient()
  const [activeTab, setActiveTab] = useState<WorkbenchTab>('pending')
  const [queueFilter, setQueueFilter] = useState<QueueFilter>('all')
  const [showReviewed, setShowReviewed] = useState(false)
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [triggeringSourceId, setTriggeringSourceId] = useState<string | null>(
    null,
  )

  const specialtiesQuery = useQuery({
    queryKey: ['catalog', 'specialties'],
    queryFn: fetchSpecialties,
  })

  const sourcesQuery = useQuery({
    queryKey: ['ingestion', 'data-sources'],
    queryFn: fetchIngestionDataSources,
  })

  const crawlRunsQuery = useQuery({
    queryKey: ['ingestion', 'crawl-runs'],
    queryFn: () => fetchCrawlRuns({ limit: 50 }),
    refetchInterval: (query) => {
      const runs = query.state.data ?? []
      return runs.some((r) => ACTIVE_CRAWL_STATUSES.has(r.status))
        ? 2500
        : false
    },
  })

  const hasActiveRun = (crawlRunsQuery.data ?? []).some((r) =>
    ACTIVE_CRAWL_STATUSES.has(r.status),
  )

  const stagedChangesQuery = useQuery({
    queryKey: ['ingestion', 'staged-changes', showReviewed ? 'all' : 'pending'],
    queryFn: () =>
      fetchStagedChanges({
        reviewStatus: showReviewed ? undefined : 'pending',
        limit: 200,
      }),
    refetchInterval: hasActiveRun ? 2500 : false,
  })

  const invalidateIngestion = () => {
    void queryClient.invalidateQueries({ queryKey: ['ingestion'] })
    void queryClient.invalidateQueries({ queryKey: ['catalog'] })
  }

  const triggerMutation = useMutation({
    mutationFn: async (source: DataSource) => {
      setTriggeringSourceId(source.id)
      return triggerCrawlRun(source.id, { crawlMode: source.crawlMode })
    },
    onSuccess: (_run, source) => {
      setErrorMessage(null)
      setNotice(
        `Started checking ${source.name}. New updates will appear in Pending Review automatically once finished.`,
      )
      invalidateIngestion()
    },
    onError: (err) => {
      setErrorMessage(formatApiError(err))
    },
    onSettled: () => {
      setTriggeringSourceId(null)
    },
  })

  const approveMutation = useMutation({
    mutationFn: ({
      changeId,
      payload,
    }: {
      changeId: string
      payload: ApproveStagedChangePayload
    }) => approveStagedChange(changeId, payload),
    onSuccess: (updated) => {
      setErrorMessage(null)
      setNotice(
        `Published ${getStagedChangeDisplayName(updated)} to the public doctor directory.`,
      )
      setExpandedId(null)
      invalidateIngestion()
    },
    onError: (err) => {
      setErrorMessage(formatApiError(err))
    },
  })

  const mergeMutation = useMutation({
    mutationFn: ({
      changeId,
      payload,
    }: {
      changeId: string
      payload: MergeStagedChangePayload
    }) => mergeStagedChange(changeId, payload),
    onSuccess: (updated) => {
      setErrorMessage(null)
      setNotice(
        `Combined ${getStagedChangeDisplayName(updated)} with the existing doctor profile.`,
      )
      setExpandedId(null)
      invalidateIngestion()
    },
    onError: (err) => {
      setErrorMessage(formatApiError(err))
    },
  })

  const rejectMutation = useMutation({
    mutationFn: ({
      changeId,
      payload,
    }: {
      changeId: string
      payload: RejectStagedChangePayload
    }) => rejectStagedChange(changeId, payload),
    onSuccess: (updated) => {
      setErrorMessage(null)
      setNotice(
        `Declined update for ${getStagedChangeDisplayName(updated)}. The public directory was not changed.`,
      )
      setExpandedId(null)
      invalidateIngestion()
    },
    onError: (err) => {
      setErrorMessage(formatApiError(err))
    },
  })

  const specialties = specialtiesQuery.data ?? []
  const sources = sourcesQuery.data ?? []
  const crawlRuns = crawlRunsQuery.data ?? []
  const stagedChanges = stagedChangesQuery.data ?? []

  const specialtyByCode = new Map<string, Specialty>()
  for (const spec of specialties) {
    specialtyByCode.set(spec.code.toLowerCase(), spec)
  }

  const sourceById = new Map<string, DataSource>()
  for (const src of sources) {
    sourceById.set(src.id, src)
  }

  const latestRunBySourceId = new Map<string, CrawlRun>()
  for (const run of crawlRuns) {
    if (!latestRunBySourceId.has(run.sourceId)) {
      latestRunBySourceId.set(run.sourceId, run)
    }
  }

  const filterCounts = {
    all: stagedChanges.length,
    new: 0,
    update: 0,
    duplicate: 0,
    unmapped: 0,
  }
  const filteredChanges: StagedChange[] = []

  for (const item of stagedChanges) {
    const isDup =
      item.changeType === 'duplicate_candidate' ||
      item.duplicateCandidates.length > 0
    const isUnmapped = item.unmappedSpecialtyLabels.length > 0

    if (item.changeType === 'new') filterCounts.new += 1
    if (item.changeType === 'update') filterCounts.update += 1
    if (isDup) filterCounts.duplicate += 1
    if (isUnmapped) filterCounts.unmapped += 1

    const matches =
      queueFilter === 'all' ||
      (queueFilter === 'new' && item.changeType === 'new') ||
      (queueFilter === 'update' && item.changeType === 'update') ||
      (queueFilter === 'duplicate' && isDup) ||
      (queueFilter === 'unmapped' && isUnmapped)

    if (matches) {
      filteredChanges.push(item)
    }
  }

  const pendingCount = stagedChanges.filter(
    (c) => c.reviewStatus === 'pending',
  ).length

  const effectiveExpandedId =
    expandedId !== null ? expandedId : (filteredChanges[0]?.id ?? '')

  const isReviewActionBusy =
    approveMutation.isPending ||
    mergeMutation.isPending ||
    rejectMutation.isPending

  const isInitialLoading =
    sourcesQuery.isLoading || stagedChangesQuery.isLoading

  return (
    <div className="min-h-dvh bg-[#F9FAFB] pb-20 text-slate-900">
      <div className="mx-auto max-w-5xl px-6 pt-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-900">
              Doctor Directory Review
            </h1>
            <p className="mt-0.5 text-xs text-slate-500">
              Review incoming doctor listings and clinic schedules, combine
              duplicate profiles, and check approved hospital websites for
              updates.
            </p>
          </div>
          <button
            type="button"
            onClick={() => invalidateIngestion()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw
              className={`size-3.5 ${
                stagedChangesQuery.isFetching || crawlRunsQuery.isFetching
                  ? 'animate-spin'
                  : ''
              }`}
              aria-hidden="true"
            />
            Refresh queue
          </button>
        </div>

        {/* Variant B Top-Level Tabs */}
        <div
          role="tablist"
          aria-label="Directory review sections"
          className="mt-5 flex items-center gap-1 border-b border-slate-200"
        >
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'pending'}
            onClick={() => setActiveTab('pending')}
            className={`border-b-2 px-4 py-2.5 text-xs font-semibold transition-colors ${
              activeTab === 'pending'
                ? 'border-teal-700 text-teal-800'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            Pending Review ({pendingCount} waiting)
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'sources'}
            onClick={() => setActiveTab('sources')}
            className={`border-b-2 px-4 py-2.5 text-xs font-semibold transition-colors ${
              activeTab === 'sources'
                ? 'border-teal-700 text-teal-800'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            Hospital Websites ({sources.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'history'}
            onClick={() => setActiveTab('history')}
            className={`border-b-2 px-4 py-2.5 text-xs font-semibold transition-colors ${
              activeTab === 'history'
                ? 'border-teal-700 text-teal-800'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            Check History ({crawlRuns.length})
          </button>
        </div>

        {notice ? (
          <div
            role="status"
            className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900"
          >
            {notice}
          </div>
        ) : null}

        {errorMessage ? (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-xs font-medium text-red-900"
          >
            {errorMessage}
          </div>
        ) : null}

        {isInitialLoading ? (
          <div className="mt-10 flex items-center justify-center gap-2 text-sm text-slate-500">
            <Spinner className="size-4" />
            Loading directory review queue…
          </div>
        ) : null}

        {/* TAB 1: Pending Review Queue + Expanded Variant C Diff Card */}
        {!isInitialLoading && activeTab === 'pending' ? (
          <div className="mt-5 space-y-4">
            {/* Queue filter pills */}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-1.5">
                {(
                  [
                    ['all', `All (${filterCounts.all})`],
                    ['new', `New profiles (${filterCounts.new})`],
                    ['update', `Updated (${filterCounts.update})`],
                    [
                      'duplicate',
                      `Possible duplicates (${filterCounts.duplicate})`,
                    ],
                    [
                      'unmapped',
                      `Needs specialty match (${filterCounts.unmapped})`,
                    ],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => {
                      setQueueFilter(key)
                      setExpandedId(null)
                    }}
                    className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                      queueFilter === key
                        ? 'bg-teal-700 text-white'
                        : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <label className="inline-flex items-center gap-2 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={showReviewed}
                  onChange={(e) => {
                    setShowReviewed(e.target.checked)
                    setExpandedId(null)
                  }}
                  className="size-3.5 rounded border-slate-300 text-teal-700"
                />
                Include completed reviews
              </label>
            </div>

            {filteredChanges.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
                <p className="text-sm font-medium text-slate-800">
                  No updates waiting in this view.
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Switch filters or open Hospital Websites to check an approved
                  hospital directory for new listings.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                {filteredChanges.map((item) => {
                  const isOpen = effectiveExpandedId === item.id
                  const displayName = getStagedChangeDisplayName(item)
                  const specialtyLabel = getStagedChangeSpecialtySummary(
                    item,
                    specialtyByCode,
                  )
                  const summary = getStagedChangeSummaryLine(item)
                  const statusLabel = formatReviewStatusLabel(item.reviewStatus)

                  return (
                    <article
                      key={item.id}
                      data-testid="staged-change-row"
                      className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs"
                    >
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        onClick={() => setExpandedId(isOpen ? '' : item.id)}
                        className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left hover:bg-slate-50"
                      >
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <h2 className="text-sm font-semibold text-slate-900">
                              {displayName}
                            </h2>
                            <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                              {specialtyLabel}
                            </span>
                            {item.duplicateCandidates.length > 0 ? (
                              <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                                <AlertTriangle
                                  className="size-3"
                                  aria-hidden="true"
                                />
                                Possible Duplicate
                              </span>
                            ) : null}
                            {item.unmappedSpecialtyLabels.length > 0 ? (
                              <span className="inline-flex items-center gap-1 rounded bg-teal-100 px-2 py-0.5 text-[11px] font-semibold text-teal-900">
                                <Tag className="size-3" aria-hidden="true" />
                                Needs specialty match
                              </span>
                            ) : null}
                          </div>
                          <p className="text-xs text-slate-600">{summary}</p>
                        </div>

                        <div className="flex shrink-0 items-center gap-3">
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                              item.reviewStatus === 'pending'
                                ? 'bg-amber-100 text-amber-800'
                                : item.reviewStatus === 'rejected'
                                  ? 'bg-red-100 text-red-800'
                                  : 'bg-emerald-100 text-emerald-800'
                            }`}
                          >
                            {statusLabel}
                          </span>
                          {isOpen ? (
                            <ChevronUp
                              className="size-4 text-slate-400"
                              aria-hidden="true"
                            />
                          ) : (
                            <ChevronDown
                              className="size-4 text-slate-400"
                              aria-hidden="true"
                            />
                          )}
                        </div>
                      </button>

                      {isOpen ? (
                        <StagedChangeCard
                          change={item}
                          source={sourceById.get(item.sourceId)}
                          specialties={specialties}
                          specialtyByCode={specialtyByCode}
                          isBusy={isReviewActionBusy}
                          onApprove={(changeId, payload) =>
                            approveMutation.mutate({ changeId, payload })
                          }
                          onMerge={(changeId, payload) =>
                            mergeMutation.mutate({ changeId, payload })
                          }
                          onReject={(changeId, payload) =>
                            rejectMutation.mutate({ changeId, payload })
                          }
                        />
                      ) : null}
                    </article>
                  )
                })}
              </div>
            )}
          </div>
        ) : null}

        {/* TAB 2: Hospital Websites (Data Sources) */}
        {!isInitialLoading && activeTab === 'sources' ? (
          <DataSourcesTab
            sources={sources}
            latestRunBySourceId={latestRunBySourceId}
            triggeringSourceId={triggeringSourceId}
            onTriggerCrawl={(src) => triggerMutation.mutate(src)}
          />
        ) : null}

        {/* TAB 3: Check History (Crawl Runs) */}
        {!isInitialLoading && activeTab === 'history' ? (
          <CrawlHistoryTab
            runs={crawlRuns}
            sourceById={sourceById}
            onRefresh={() => {
              void crawlRunsQuery.refetch()
            }}
            isRefreshing={crawlRunsQuery.isFetching}
          />
        ) : null}
      </div>
    </div>
  )
}
