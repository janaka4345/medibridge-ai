import { useState } from 'react'
import {
  AlertTriangle,
  Check,
  ExternalLink,
  GitMerge,
  Lock,
  Play,
  RefreshCw,
  X,
} from 'lucide-react'
import type { AdminReviewVariantProps } from './types'

/**
 * Variant A — Split Inbox + Side-by-Side Field Diff
 * Top compact Data Sources crawl strip, left queue list, right 2-column Current vs Incoming table.
 */
export function AdminReviewVariantA({
  sources,
  changes,
  selectedChangeId,
  lastActionNotice,
  onSelectChange,
  onTriggerCrawl,
  onApprove,
  onReject,
  onMergeDuplicate,
  onResetQueue,
}: AdminReviewVariantProps) {
  const [rejectReason, setRejectReason] = useState('')
  const selected = changes.find((c) => c.id === selectedChangeId) ?? changes[0]
  const pendingCount = changes.filter((c) => c.status === 'pending').length

  return (
    <div className="flex min-h-dvh flex-col bg-slate-50 pb-20 text-slate-900">
      {/* Top Ops Header */}
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-6 py-3">
        <div>
          <h1 className="text-sm font-bold text-slate-900">
            MediBridge Catalog Administrator — Staged Review Inbox
          </h1>
          <p className="text-xs text-slate-500">
            Role: Catalog Administrator · Zero-diff heartbeats auto-hidden · {pendingCount} pending
          </p>
        </div>
        <button
          type="button"
          onClick={onResetQueue}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="size-3.5" />
          Reset demo queue
        </button>
      </header>

      {/* Compact Data Sources Strip */}
      <section className="border-b border-slate-200 bg-white px-6 py-3">
        <div className="flex flex-wrap items-center gap-3">
          <span className="text-xs font-semibold text-slate-600">Data Sources:</span>
          {sources.map((src) => {
            const blocked = src.legalClearance !== 'approved'
            return (
              <div
                key={src.id}
                className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs"
              >
                <span className="font-medium text-slate-800">{src.name}</span>
                <span className="text-[11px] text-slate-500">
                  {src.lastStatus === 'running' ? 'Crawling…' : src.lastCrawlAt}
                </span>
                {blocked ? (
                  <span
                    title="Blocked until legal_clearance_status == approved"
                    className="inline-flex items-center gap-1 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800"
                  >
                    <Lock className="size-3" />
                    Legal pending
                  </span>
                ) : (
                  <button
                    type="button"
                    disabled={src.lastStatus === 'running'}
                    onClick={() => onTriggerCrawl(src.id)}
                    className="inline-flex items-center gap-1 rounded bg-slate-900 px-2 py-0.5 text-[11px] font-medium text-white hover:bg-slate-700 disabled:opacity-40"
                  >
                    <Play className="size-3" />
                    Run Crawl
                  </button>
                )}
              </div>
            )
          })}
        </div>
      </section>

      {lastActionNotice && (
        <div className="border-b border-emerald-200 bg-emerald-50 px-6 py-2 text-xs font-medium text-emerald-900">
          {lastActionNotice}
        </div>
      )}

      {/* Split Master-Detail */}
      <div className="grid flex-1 grid-cols-1 lg:grid-cols-12">
        {/* Left Queue */}
        <aside className="border-r border-slate-200 bg-white lg:col-span-4">
          <div className="border-b border-slate-100 px-4 py-2.5 text-xs font-semibold text-slate-600">
            Staged Changes ({changes.length})
          </div>
          <ul className="divide-y divide-slate-100">
            {changes.map((item) => {
              const active = item.id === selected?.id
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => onSelectChange(item.id)}
                    className={`w-full px-4 py-3.5 text-left transition-colors ${
                      active ? 'bg-teal-50/70' : 'hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-900">
                        {item.doctorName}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          item.status === 'pending'
                            ? 'bg-amber-100 text-amber-800'
                            : item.status === 'approved' || item.status === 'merged'
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-red-100 text-red-800'
                        }`}
                      >
                        {item.status}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {item.id} · {item.specialty} · {item.sourceName}
                    </p>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-700">
                      {item.summary}
                    </p>
                  </button>
                </li>
              )
            })}
          </ul>
        </aside>

        {/* Right Side-by-Side Diff */}
        {selected && (
          <main className="flex flex-col justify-between p-6 lg:col-span-8">
            <div className="space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-lg font-bold text-slate-900">
                      {selected.doctorName}
                    </h2>
                    <span className="rounded bg-slate-200 px-2 py-0.5 text-xs font-medium text-slate-700">
                      {selected.changeType.replaceAll('_', ' ')}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Observed {selected.observedAt} from {selected.sourceName}
                  </p>
                </div>
                <a
                  href={selected.sourceUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Open source page
                  <ExternalLink className="size-3.5" />
                </a>
              </div>

              {selected.duplicateCandidate && (
                <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950">
                  <div className="flex items-center gap-2 font-semibold">
                    <AlertTriangle className="size-4 text-amber-700" />
                    Duplicate candidate detected ({Math.round(selected.duplicateCandidate.similarityScore * 100)}% pg_trgm match)
                  </div>
                  <p className="mt-1">
                    Matches existing Verified Profile{' '}
                    <strong>{selected.duplicateCandidate.fullName}</strong> (
                    {selected.duplicateCandidate.slmcNumber}) at{' '}
                    {selected.duplicateCandidate.hospital}.
                  </p>
                  <p className="mt-1 text-[11px] text-amber-800">
                    {selected.duplicateCandidate.matchReason}
                  </p>
                </div>
              )}

              {/* 2-Column Field Diff Table */}
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
                <table className="w-full border-collapse text-left text-xs">
                  <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                    <tr>
                      <th className="w-1/4 px-4 py-2.5 font-semibold">Field</th>
                      <th className="w-[37.5%] px-4 py-2.5 font-semibold">
                        Current Live Catalog
                      </th>
                      <th className="w-[37.5%] px-4 py-2.5 font-semibold">
                        Incoming Staged Change
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {selected.diffs.map((row) => (
                      <tr
                        key={row.field}
                        className={row.changed ? 'bg-teal-50/40' : ''}
                      >
                        <td className="px-4 py-3 font-medium text-slate-700">
                          {row.field}
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          {row.currentValue ?? (
                            <span className="italic text-slate-400">— none —</span>
                          )}
                        </td>
                        <td
                          className={`px-4 py-3 ${
                            row.changed
                              ? 'font-semibold text-teal-900'
                              : 'text-slate-600'
                          }`}
                        >
                          {row.incomingValue ?? (
                            <span className="italic text-slate-400">— removed —</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Sticky Action Bar */}
            <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <div className="flex flex-1 items-center gap-2">
                <input
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="Optional rejection / audit note…"
                  className="w-full max-w-xs rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                />
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={selected.status !== 'pending'}
                  onClick={() => {
                    onReject(selected.id, rejectReason || 'Rejected during catalog review')
                    setRejectReason('')
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-red-300 bg-white px-3.5 py-2 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-40"
                >
                  <X className="size-3.5" />
                  Reject
                </button>

                {selected.duplicateCandidate && (
                  <button
                    type="button"
                    disabled={selected.status !== 'pending'}
                    onClick={() => onMergeDuplicate(selected.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-40"
                  >
                    <GitMerge className="size-3.5" />
                    Merge into {selected.duplicateCandidate.slmcNumber}
                  </button>
                )}

                <button
                  type="button"
                  disabled={selected.status !== 'pending'}
                  onClick={() => onApprove(selected.id)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-40"
                >
                  <Check className="size-3.5" />
                  Approve &amp; Publish
                </button>
              </div>
            </div>
          </main>
        )}
      </div>
    </div>
  )
}
