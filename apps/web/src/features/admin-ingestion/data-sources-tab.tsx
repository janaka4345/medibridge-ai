import { ExternalLink, Lock, Play } from 'lucide-react'

import {
  ACTIVE_CRAWL_STATUSES,
  formatClearanceLabel,
  formatTimestamp,
  getSafeExternalUrl,
} from './diff-model'
import type { CrawlRun, DataSource } from './types'

export interface DataSourcesTabProps {
  sources: DataSource[]
  latestRunBySourceId: Map<string, CrawlRun>
  triggeringSourceId: string | null
  onTriggerCrawl: (source: DataSource) => void
}

export function DataSourcesTab({
  sources,
  latestRunBySourceId,
  triggeringSourceId,
  onTriggerCrawl,
}: DataSourcesTabProps) {
  if (sources.length === 0) {
    return (
      <div className="mt-5 rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-600">
        No hospital websites are configured yet.
      </div>
    )
  }

  return (
    <div className="mt-5 grid gap-4 md:grid-cols-2">
      {sources.map((src) => {
        const blocked =
          src.legalClearanceStatus !== 'approved' || !src.isEnabled
        const clearanceLabel = formatClearanceLabel(src.legalClearanceStatus)
        const latestRun = latestRunBySourceId.get(src.id)
        const isRunning =
          triggeringSourceId === src.id ||
          (latestRun ? ACTIVE_CRAWL_STATUSES.has(latestRun.status) : false)
        const safeUrl = getSafeExternalUrl(src.baseUrl)
        const displayHost = safeUrl
          ? new URL(safeUrl).hostname.replace(/^www\./, '')
          : src.baseUrl

        return (
          <article
            key={src.id}
            data-testid={`data-source-card-${src.code}`}
            className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">
                    {src.name}
                  </h2>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {safeUrl ? (
                      <a
                        href={safeUrl}
                        target="_blank"
                        rel="noreferrer noopener"
                        className="inline-flex items-center gap-1 hover:text-teal-700 hover:underline"
                      >
                        {displayHost}
                        <ExternalLink className="size-3" aria-hidden="true" />
                      </a>
                    ) : (
                      displayHost
                    )}
                  </p>
                </div>
                <span
                  className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                    blocked
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-emerald-100 text-emerald-800'
                  }`}
                >
                  {clearanceLabel}
                </span>
              </div>

              <dl className="mt-4 grid grid-cols-3 gap-2 rounded-lg bg-slate-50 p-3 text-xs">
                <div>
                  <dt className="text-slate-500">Last checked</dt>
                  <dd className="mt-0.5 font-medium text-slate-800">
                    {formatTimestamp(
                      latestRun?.finishedAt ?? latestRun?.createdAt,
                    )}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Updates found</dt>
                  <dd className="mt-0.5 font-medium text-slate-800">
                    {latestRun ? latestRun.stagedChangesCreated : 0}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">Check speed</dt>
                  <dd className="mt-0.5 font-medium text-slate-800">
                    Every {src.crawlDelaySec}s
                  </dd>
                </div>
              </dl>

              {src.legalClearanceNotes ? (
                <p className="mt-3 text-xs leading-relaxed text-slate-600">
                  {src.legalClearanceNotes}
                </p>
              ) : null}
            </div>

            <div className="mt-4">
              {blocked ? (
                <div className="flex items-center gap-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
                  <Lock className="size-3.5 shrink-0" aria-hidden="true" />
                  {src.legalClearanceStatus === 'revoked'
                    ? 'Checks are paused for this hospital website.'
                    : 'Waiting for hospital permission before checking this website.'}
                </div>
              ) : (
                <button
                  type="button"
                  disabled={isRunning}
                  onClick={() => onTriggerCrawl(src)}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <Play className="size-3.5" aria-hidden="true" />
                  {isRunning
                    ? 'Checking website for updates…'
                    : 'Check website for updates'}
                </button>
              )}
            </div>
          </article>
        )
      })}
    </div>
  )
}
