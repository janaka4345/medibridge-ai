import { useEffect } from 'react'
import {
  AlertTriangle,
  Check,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  GitMerge,
  Keyboard,
  Lock,
  Play,
  RefreshCw,
  ShieldCheck,
  X,
} from 'lucide-react'
import type { AdminReviewVariantProps } from './types'

/**
 * Variant C — Keyboard-First Focus Triage Workstation
 * Dark slate operator header, left Data Sources sidebar, center single-item focus triage
 * with J/K navigation and A/M/R hotkeys, right Provenance & Audit Inspector.
 */
export function AdminReviewVariantC({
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
  const currentIndex = Math.max(
    0,
    changes.findIndex((c) => c.id === selectedChangeId),
  )
  const current = changes[currentIndex] ?? changes[0]

  const goRelative = (delta: number) => {
    if (changes.length === 0) return
    const next = (currentIndex + delta + changes.length) % changes.length
    onSelectChange(changes[next].id)
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.isContentEditable)
      ) {
        return
      }
      if (!current) return
      const key = e.key.toLowerCase()
      if (key === 'j') {
        goRelative(1)
      } else if (key === 'k') {
        goRelative(-1)
      } else if (key === 'a' && current.status === 'pending') {
        onApprove(current.id)
      } else if (key === 'r' && current.status === 'pending') {
        onReject(current.id, 'Rejected via keyboard triage (R)')
      } else if (
        key === 'm' &&
        current.status === 'pending' &&
        current.duplicateCandidate
      ) {
        onMergeDuplicate(current.id)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [current, currentIndex, changes, onApprove, onReject, onMergeDuplicate])

  return (
    <div className="flex min-h-dvh flex-col bg-slate-100 pb-20 text-slate-900">
      {/* Dark Slate Operator Header */}
      <header className="flex flex-wrap items-center justify-between gap-3 bg-[#0F172A] px-5 py-3 text-slate-100">
        <div className="flex items-center gap-3">
          <span className="text-sm font-bold tracking-tight text-white">
            MediBridge Catalog Ops
          </span>
          <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-teal-300">
            Focus Triage Mode
          </span>
        </div>

        <div className="flex items-center gap-4 text-[11px] text-slate-300">
          <span className="hidden items-center gap-1.5 sm:inline-flex">
            <Keyboard className="size-3.5 text-slate-400" />
            <kbd className="rounded bg-slate-800 px-1.5 py-0.5 font-mono">J/K</kbd> next/prev
            <kbd className="rounded bg-slate-800 px-1.5 py-0.5 font-mono">A</kbd> approve
            <kbd className="rounded bg-slate-800 px-1.5 py-0.5 font-mono">M</kbd> merge
            <kbd className="rounded bg-slate-800 px-1.5 py-0.5 font-mono">R</kbd> reject
          </span>
          <button
            type="button"
            onClick={onResetQueue}
            className="inline-flex items-center gap-1 rounded bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700"
          >
            <RefreshCw className="size-3" />
            Reset
          </button>
        </div>
      </header>

      {lastActionNotice && (
        <div className="border-b border-emerald-300 bg-emerald-50 px-5 py-2 text-xs font-medium text-emerald-950">
          {lastActionNotice}
        </div>
      )}

      {/* 3-Column Operator Layout */}
      <div className="grid flex-1 grid-cols-1 lg:grid-cols-12">
        {/* Left Sidebar: Crawl Sources */}
        <aside className="border-r border-slate-200 bg-white p-4 lg:col-span-3">
          <h2 className="text-xs font-bold text-slate-500">
            Allowlisted Data Sources
          </h2>
          <div className="mt-3 space-y-2.5">
            {sources.map((src) => {
              const blocked = src.legalClearance !== 'approved'
              return (
                <div
                  key={src.id}
                  className="rounded-lg border border-slate-200 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="font-semibold text-slate-900">{src.name}</span>
                    {blocked ? (
                      <Lock className="size-3.5 text-amber-600" />
                    ) : (
                      <ShieldCheck className="size-3.5 text-emerald-600" />
                    )}
                  </div>
                  <p className="mt-1 text-[11px] text-slate-500">
                    {src.domain} · {src.lastCrawlAt}
                  </p>
                  {!blocked ? (
                    <button
                      type="button"
                      disabled={src.lastStatus === 'running'}
                      onClick={() => onTriggerCrawl(src.id)}
                      className="mt-2 inline-flex w-full items-center justify-center gap-1 rounded bg-slate-900 py-1 text-[11px] font-medium text-white hover:bg-slate-700 disabled:opacity-40"
                    >
                      <Play className="size-3" />
                      {src.lastStatus === 'running' ? 'Running…' : 'Trigger Crawl'}
                    </button>
                  ) : (
                    <p className="mt-2 text-[10px] font-medium text-amber-700">
                      Blocked: pending legal clearance
                    </p>
                  )}
                </div>
              )
            })}
          </div>
        </aside>

        {/* Center Canvas: Single Record Focus */}
        {current && (
          <main className="flex flex-col justify-between p-6 lg:col-span-6">
            <div className="space-y-4">
              {/* Pager */}
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-600">
                  Item {currentIndex + 1} of {changes.length} · {current.id}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => goRelative(-1)}
                    className="inline-flex size-7 items-center justify-center rounded-md border border-slate-300 bg-white hover:bg-slate-50"
                    aria-label="Previous staged change"
                  >
                    <ChevronLeft className="size-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => goRelative(1)}
                    className="inline-flex size-7 items-center justify-center rounded-md border border-slate-300 bg-white hover:bg-slate-50"
                    aria-label="Next staged change"
                  >
                    <ChevronRight className="size-4" />
                  </button>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold text-slate-900">
                      {current.doctorName}
                    </h2>
                    <p className="text-xs text-slate-500">
                      {current.specialty} · {current.changeType.replaceAll('_', ' ')}
                    </p>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                      current.status === 'pending'
                        ? 'bg-amber-100 text-amber-800'
                        : current.status === 'rejected'
                          ? 'bg-red-100 text-red-800'
                          : 'bg-emerald-100 text-emerald-800'
                    }`}
                  >
                    {current.status}
                  </span>
                </div>

                {current.duplicateCandidate && (
                  <div className="mt-4 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                    <p className="flex items-center gap-1.5 font-semibold">
                      <AlertTriangle className="size-4 text-amber-700" />
                      Possible duplicate of {current.duplicateCandidate.fullName} (
                      {current.duplicateCandidate.slmcNumber}) —{' '}
                      {Math.round(current.duplicateCandidate.similarityScore * 100)}%
                    </p>
                  </div>
                )}

                <div className="mt-4 divide-y divide-slate-100">
                  {current.diffs.map((d) => (
                    <div
                      key={d.field}
                      className="grid grid-cols-12 gap-2 py-2.5 text-xs"
                    >
                      <span className="col-span-4 font-medium text-slate-500">
                        {d.field}
                      </span>
                      <div className="col-span-8 space-y-0.5">
                        {d.changed ? (
                          <>
                            {d.currentValue && (
                              <p className="text-red-700 line-through">
                                {d.currentValue}
                              </p>
                            )}
                            <p className="font-semibold text-emerald-800">
                              {d.incomingValue}
                            </p>
                          </>
                        ) : (
                          <p className="text-slate-700">{d.incomingValue}</p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {/* Bottom Focus Decision Controls */}
            <div className="mt-5 grid grid-cols-3 gap-2.5">
              <button
                type="button"
                disabled={current.status !== 'pending'}
                onClick={() => onReject(current.id, 'Rejected in Focus Triage')}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-red-300 bg-white py-3 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-40"
              >
                <X className="size-4" />
                Reject (R)
              </button>

              <button
                type="button"
                disabled={current.status !== 'pending' || !current.duplicateCandidate}
                onClick={() => onMergeDuplicate(current.id)}
                className="flex items-center justify-center gap-1.5 rounded-xl bg-amber-600 py-3 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-35"
              >
                <GitMerge className="size-4" />
                Merge (M)
              </button>

              <button
                type="button"
                disabled={current.status !== 'pending'}
                onClick={() => onApprove(current.id)}
                className="flex items-center justify-center gap-1.5 rounded-xl bg-teal-700 py-3 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-40"
              >
                <Check className="size-4" />
                Approve (A)
              </button>
            </div>
          </main>
        )}

        {/* Right Sidebar: Provenance & Audit Inspector */}
        {current && (
          <aside className="border-l border-slate-200 bg-white p-4 lg:col-span-3">
            <h2 className="text-xs font-bold text-slate-500">
              Provenance &amp; Audit
            </h2>
            <dl className="mt-3 space-y-3 text-xs">
              <div>
                <dt className="text-slate-400">Source</dt>
                <dd className="font-medium text-slate-800">{current.sourceName}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Observed timestamp</dt>
                <dd className="font-mono text-[11px] text-slate-800">
                  {current.observedAt}
                </dd>
              </div>
              <div>
                <dt className="text-slate-400">SLMC Verification</dt>
                <dd className="font-medium text-slate-800">
                  {current.slmcNumber ?? 'Not provided (unverified_sourced)'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-400">Source Page</dt>
                <dd className="mt-1">
                  <a
                    href={current.sourceUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-teal-700 hover:underline"
                  >
                    Inspect original HTML
                    <ExternalLink className="size-3" />
                  </a>
                </dd>
              </div>
            </dl>
          </aside>
        )}
      </div>
    </div>
  )
}
