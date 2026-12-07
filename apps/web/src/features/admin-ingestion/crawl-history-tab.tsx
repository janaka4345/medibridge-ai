import { AlertTriangle, CheckCircle2, Clock, RefreshCw } from 'lucide-react'

import {
  ACTIVE_CRAWL_STATUSES,
  formatCrawlRunStatusLabel,
  formatTimestamp,
} from './diff-model'
import type { CrawlRun, DataSource } from './types'

export interface CrawlHistoryTabProps {
  runs: CrawlRun[]
  sourceById: Map<string, DataSource>
  onRefresh: () => void
  isRefreshing: boolean
}

export function CrawlHistoryTab({
  runs,
  sourceById,
  onRefresh,
  isRefreshing,
}: CrawlHistoryTabProps) {
  return (
    <div className="mt-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-600">
          Recent hospital website checks, listing counts, and layout change
          alerts.
        </p>
        <button
          type="button"
          onClick={onRefresh}
          disabled={isRefreshing}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw
            className={`size-3.5 ${isRefreshing ? 'animate-spin' : ''}`}
            aria-hidden="true"
          />
          Refresh history
        </button>
      </div>

      {runs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-600">
          No website checks have run yet. Open the Hospital Websites tab to
          start a check.
        </div>
      ) : (
        <div className="space-y-3">
          {runs.map((run) => {
            const source = sourceById.get(run.sourceId)
            const isDrift = run.status === 'drift_aborted'
            const isFailed = run.status === 'failed'
            const isActive = ACTIVE_CRAWL_STATUSES.has(run.status)

            return (
              <article
                key={run.id}
                data-testid="crawl-run-card"
                className={`rounded-xl border bg-white p-4 shadow-xs ${
                  isDrift || isFailed ? 'border-amber-300' : 'border-slate-200'
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900">
                      {source?.name ?? 'Hospital website check'}
                    </h2>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Started {formatTimestamp(run.startedAt ?? run.createdAt)}
                      {run.finishedAt
                        ? ` · Finished ${formatTimestamp(run.finishedAt)}`
                        : ''}
                    </p>
                  </div>

                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                      isDrift || isFailed
                        ? 'bg-red-100 text-red-800'
                        : isActive
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-emerald-100 text-emerald-800'
                    }`}
                  >
                    {isDrift || isFailed ? (
                      <AlertTriangle className="size-3" aria-hidden="true" />
                    ) : isActive ? (
                      <Clock className="size-3" aria-hidden="true" />
                    ) : (
                      <CheckCircle2 className="size-3" aria-hidden="true" />
                    )}
                    {formatCrawlRunStatusLabel(run.status)}
                  </span>
                </div>

                {isDrift || isFailed ? (
                  <div
                    role="alert"
                    className="mt-3 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-950"
                  >
                    <p className="font-semibold">
                      {isDrift
                        ? 'Layout alert: this hospital website may have changed its page design.'
                        : 'This website check did not complete.'}
                    </p>
                    <p className="mt-1 text-[11px] text-amber-900">
                      {isDrift
                        ? 'Automatic updates were paused to protect the public directory. Ask the operations team to confirm the hospital page layout before retrying.'
                        : 'No changes were published to the public directory. You can retry the check from the Hospital Websites tab.'}
                    </p>
                  </div>
                ) : null}

                <dl className="mt-3 grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-3 text-xs sm:grid-cols-5">
                  <div>
                    <dt className="text-slate-500">Profiles checked</dt>
                    <dd className="mt-0.5 font-semibold text-slate-900">
                      {run.itemsScraped}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Waiting review</dt>
                    <dd className="mt-0.5 font-semibold text-teal-800">
                      {run.stagedChangesCreated}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Unchanged</dt>
                    <dd className="mt-0.5 font-medium text-slate-800">
                      {run.itemsUnchangedHeartbeat}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Skipped</dt>
                    <dd className="mt-0.5 font-medium text-slate-800">
                      {run.itemsSkippedNonDoctor + run.itemsInvalid}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Opt-out protected</dt>
                    <dd className="mt-0.5 font-medium text-slate-800">
                      {run.itemsSuppressedOptOut}
                    </dd>
                  </div>
                </dl>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
