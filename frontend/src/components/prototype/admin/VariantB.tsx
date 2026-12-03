import { useState } from 'react'
import {
  AlertTriangle,
  Check,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  GitMerge,
  Lock,
  Play,
  RefreshCw,
  X,
} from 'lucide-react'
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/components/ui/tooltip'
import type { AdminReviewVariantProps } from './types'

const CHANGE_TYPE_LABELS: Record<string, string> = {
  schedule_update: 'Schedule update',
  potential_duplicate: 'Possible duplicate',
  new_unverified_profile: 'New doctor (unverified)',
}

const CLEARANCE_LABELS: Record<string, string> = {
  approved: 'Approved',
  pending_legal_review: 'Permission pending',
  suspended: 'Paused',
}

/**
 * Variant B (Refined Hybrid B + C) — Plain-English Tabbed Review + Expandable Doctor Card
 */
export function AdminReviewVariantB({
  sources,
  changes,
  lastActionNotice,
  onTriggerCrawl,
  onApprove,
  onReject,
  onMergeDuplicate,
  onResetQueue,
}: AdminReviewVariantProps) {
  const [activeTab, setActiveTab] = useState<'queue' | 'sources'>('queue')
  const [expandedId, setExpandedId] = useState<string>(changes[0]?.id ?? '')

  const pendingCount = changes.filter((c) => c.status === 'pending').length

  return (
    <div className="min-h-dvh bg-[#F9FAFB] pb-24 text-slate-900">
      <div className="mx-auto max-w-5xl px-6 pt-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-900">
              Doctor Directory Review
            </h1>
            <p className="text-xs text-slate-500">
              Review updated clinic schedules, combine duplicate listings, and check hospital websites for new information.
            </p>
          </div>
          <button
            type="button"
            onClick={onResetQueue}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="size-3.5" />
            Reset sample list
          </button>
        </div>

        {/* Top Tabs */}
        <div className="mt-5 flex items-center gap-1 border-b border-slate-200">
          <button
            type="button"
            onClick={() => setActiveTab('queue')}
            className={`border-b-2 px-4 py-2.5 text-xs font-semibold transition-colors ${
              activeTab === 'queue'
                ? 'border-teal-700 text-teal-800'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            Pending Updates ({pendingCount} waiting)
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('sources')}
            className={`border-b-2 px-4 py-2.5 text-xs font-semibold transition-colors ${
              activeTab === 'sources'
                ? 'border-teal-700 text-teal-800'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            Hospital Websites ({sources.length})
          </button>
        </div>

        {lastActionNotice && (
          <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900">
            {lastActionNotice}
          </div>
        )}

        {/* TAB 1: Expandable Doctor Review List */}
        {activeTab === 'queue' && (
          <div className="mt-5 space-y-3">
            {changes.map((item) => {
              const isOpen = expandedId === item.id
              const changeLabel =
                CHANGE_TYPE_LABELS[item.changeType] ?? item.changeType
              return (
                <article
                  key={item.id}
                  className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs"
                >
                  <button
                    type="button"
                    onClick={() => setExpandedId(isOpen ? '' : item.id)}
                    className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left hover:bg-slate-50"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-sm font-semibold text-slate-900">
                          {item.doctorName}
                        </h2>
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                          {item.specialty}
                        </span>
                        {item.duplicateCandidate && (
                          <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                            <AlertTriangle className="size-3" />
                            Possible Duplicate
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-600">{item.summary}</p>
                    </div>

                    <div className="flex items-center gap-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ${
                          item.status === 'pending'
                            ? 'bg-amber-100 text-amber-800'
                            : item.status === 'rejected'
                              ? 'bg-red-100 text-red-800'
                              : 'bg-emerald-100 text-emerald-800'
                        }`}
                      >
                        {item.status === 'pending' ? 'Needs review' : item.status}
                      </span>
                      {isOpen ? (
                        <ChevronUp className="size-4 text-slate-400" />
                      ) : (
                        <ChevronDown className="size-4 text-slate-400" />
                      )}
                    </div>
                  </button>

                  {isOpen && (
                    <div className="border-t border-slate-200 bg-slate-100/70 p-5">
                      <div className="grid gap-4 lg:grid-cols-12">
                        {/* Expanded Doctor Comparison Card */}
                        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-8">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h3 className="text-base font-bold text-slate-900">
                                {item.doctorName}
                              </h3>
                              <p className="text-xs text-slate-500">
                                {item.specialty} · {changeLabel}
                              </p>
                            </div>
                            <span
                              className={`rounded-full px-2.5 py-1 text-xs font-semibold capitalize ${
                                item.status === 'pending'
                                  ? 'bg-amber-100 text-amber-800'
                                  : item.status === 'rejected'
                                    ? 'bg-red-100 text-red-800'
                                    : 'bg-emerald-100 text-emerald-800'
                              }`}
                            >
                              {item.status === 'pending' ? 'Needs review' : item.status}
                            </span>
                          </div>

                          {item.duplicateCandidate && (
                            <div className="mt-4 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                              <p className="flex items-center gap-1.5 font-semibold">
                                <AlertTriangle className="size-4 text-amber-700" />
                                Possible duplicate of {item.duplicateCandidate.fullName} (
                                {item.duplicateCandidate.slmcNumber}) —{' '}
                                {Math.round(item.duplicateCandidate.similarityScore * 100)}% match
                              </p>
                              <p className="mt-1 text-[11px] text-amber-800">
                                {item.duplicateCandidate.matchReason}
                              </p>
                            </div>
                          )}

                          <div className="mt-4 divide-y divide-slate-100">
                            {item.diffs.map((d) => (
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

                        {/* Source Details Panel */}
                        <aside className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 lg:col-span-4">
                          <div>
                            <h4 className="text-xs font-bold text-slate-500">
                              Source Details
                            </h4>
                            <dl className="mt-3 space-y-3 text-xs">
                              <div>
                                <dt className="text-slate-400">Hospital website</dt>
                                <dd className="font-medium text-slate-800">
                                  {item.sourceName}
                                </dd>
                              </div>
                              <div>
                                <dt className="text-slate-400">Last checked</dt>
                                <dd className="text-slate-800">{item.observedAt}</dd>
                              </div>
                              <div>
                                <dt className="text-slate-400">SLMC Registration</dt>
                                <dd className="font-medium text-slate-800">
                                  {item.slmcNumber ?? 'Not listed on hospital page'}
                                </dd>
                              </div>
                              <div>
                                <dt className="text-slate-400">Original listing</dt>
                                <dd className="mt-1">
                                  <a
                                    href={item.sourceUrl}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="inline-flex items-center gap-1 font-medium text-teal-700 hover:underline"
                                  >
                                    View hospital webpage
                                    <ExternalLink className="size-3" />
                                  </a>
                                </dd>
                              </div>
                            </dl>
                          </div>
                        </aside>
                      </div>

                      {/* 3-Column Decision Controls with plain-English tooltips */}
                      <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                        <Tooltip>
                          <TooltipTrigger asChild>
                            <span className="flex w-full">
                              <button
                                type="button"
                                disabled={item.status !== 'pending'}
                                onClick={() =>
                                  onReject(item.id, 'Declined during directory review')
                                }
                                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-red-300 bg-white py-2.5 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-40"
                              >
                                <X className="size-4" />
                                Reject
                              </button>
                            </span>
                          </TooltipTrigger>
                          <TooltipContent
                            side="top"
                            sideOffset={8}
                            className="max-w-xs rounded-xl border border-slate-200 bg-white p-3 text-slate-800 shadow-lg [&>svg]:fill-white [&>svg]:bg-white"
                          >
                            <div className="space-y-1 text-left">
                              <p className="text-xs font-semibold text-red-700">
                                Decline this update
                              </p>
                              <p className="text-[11px] leading-relaxed text-slate-600">
                                Ignores this incoming update and leaves the public doctor
                                directory unchanged. Your decision is saved in the review history.
                              </p>
                            </div>
                          </TooltipContent>
                        </Tooltip>

                        <Tooltip>
                          <TooltipTrigger asChild>
                            <span className="flex w-full">
                              <button
                                type="button"
                                disabled={
                                  item.status !== 'pending' || !item.duplicateCandidate
                                }
                                onClick={() => onMergeDuplicate(item.id)}
                                className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-amber-600 py-2.5 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-35"
                              >
                                <GitMerge className="size-4" />
                                {item.duplicateCandidate
                                  ? `Merge with ${item.duplicateCandidate.fullName}`
                                  : 'Merge Duplicate'}
                              </button>
                            </span>
                          </TooltipTrigger>
                          <TooltipContent
                            side="top"
                            sideOffset={8}
                            className="max-w-xs rounded-xl border border-slate-200 bg-white p-3 text-slate-800 shadow-lg [&>svg]:fill-white [&>svg]:bg-white"
                          >
                            <div className="space-y-1 text-left">
                              <p className="text-xs font-semibold text-amber-800">
                                {item.duplicateCandidate
                                  ? `Combine with ${item.duplicateCandidate.fullName}`
                                  : 'Combine Duplicate (Not Available)'}
                              </p>
                              <p className="text-[11px] leading-relaxed text-slate-600">
                                {item.duplicateCandidate
                                  ? `Adds this hospital and clinic schedule to ${item.duplicateCandidate.fullName}'s existing verified profile instead of creating a duplicate doctor listing.`
                                  : 'Available only when an incoming listing matches a doctor already in the directory.'}
                              </p>
                            </div>
                          </TooltipContent>
                        </Tooltip>

                        <Tooltip>
                          <TooltipTrigger asChild>
                            <span className="flex w-full">
                              <button
                                type="button"
                                disabled={item.status !== 'pending'}
                                onClick={() => onApprove(item.id)}
                                className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-teal-700 py-2.5 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-40"
                              >
                                <Check className="size-4" />
                                Approve &amp; Publish
                              </button>
                            </span>
                          </TooltipTrigger>
                          <TooltipContent
                            side="top"
                            sideOffset={8}
                            className="max-w-xs rounded-xl border border-slate-200 bg-white p-3 text-slate-800 shadow-lg [&>svg]:fill-white [&>svg]:bg-white"
                          >
                            <div className="space-y-1 text-left">
                              <p className="text-xs font-semibold text-teal-800">
                                Publish to doctor directory
                              </p>
                              <p className="text-[11px] leading-relaxed text-slate-600">
                                {item.changeType === 'new_unverified_profile'
                                  ? 'Adds this doctor to the public directory marked as "Not yet verified" and shown below verified doctors.'
                                  : item.duplicateCandidate
                                    ? 'Creates a separate new doctor listing instead of combining with the existing profile. Use Merge if this is the same doctor.'
                                    : 'Updates this doctor’s public profile and clinic schedule in the directory right away.'}
                              </p>
                            </div>
                          </TooltipContent>
                        </Tooltip>
                      </div>
                    </div>
                  )}
                </article>
              )
            })}
          </div>
        )}

        {/* TAB 2: Hospital Websites */}
        {activeTab === 'sources' && (
          <div className="mt-5 grid gap-4 md:grid-cols-2">
            {sources.map((src) => {
              const blocked = src.legalClearance !== 'approved'
              const clearanceLabel =
                CLEARANCE_LABELS[src.legalClearance] ?? src.legalClearance
              return (
                <div
                  key={src.id}
                  className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold text-slate-900">
                          {src.name}
                        </h3>
                        <p className="text-xs text-slate-500">{src.domain}</p>
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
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
                        <dd className="font-medium text-slate-800">{src.lastCrawlAt}</dd>
                      </div>
                      <div>
                        <dt className="text-slate-500">Updates found</dt>
                        <dd className="font-medium text-slate-800">{src.itemsStaged}</dd>
                      </div>
                      <div>
                        <dt className="text-slate-500">Check speed</dt>
                        <dd className="font-medium text-slate-800">
                          Every {src.crawlDelaySec}s
                        </dd>
                      </div>
                    </dl>
                  </div>

                  <div className="mt-4">
                    {blocked ? (
                      <div className="flex items-center gap-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
                        <Lock className="size-3.5 shrink-0" />
                        Waiting for hospital permission before checking this website.
                      </div>
                    ) : (
                      <button
                        type="button"
                        disabled={src.lastStatus === 'running'}
                        onClick={() => onTriggerCrawl(src.id)}
                        className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-40"
                      >
                        <Play className="size-3.5" />
                        {src.lastStatus === 'running'
                          ? 'Checking website for updates…'
                          : 'Check website for updates'}
                      </button>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
