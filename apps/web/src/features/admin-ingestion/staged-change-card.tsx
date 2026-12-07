import {
  AlertTriangle,
  Check,
  ExternalLink,
  GitMerge,
  Tag,
  X,
} from 'lucide-react'
import { useState } from 'react'

import {
  buildComparisonRows,
  formatChangeTypeLabel,
  formatReviewStatusLabel,
  formatTimestamp,
  getSafeExternalUrl,
  getStagedChangeDisplayName,
  getStagedChangeSpecialtySummary,
} from './diff-model'
import type {
  DataSource,
  DuplicateCandidate,
  NewSpecialtyAliasInput,
  StagedChange,
} from './types'
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from '@/components/ui/tooltip'
import { getSpecialtyName } from '@/features/directory/formatters'
import type { Specialty } from '@/features/directory/types'

const LIGHT_TOOLTIP_CLASS =
  'max-w-xs rounded-xl border border-slate-200 bg-white p-3 text-slate-800 shadow-lg [&>svg]:fill-white [&>svg]:bg-white'

export interface StagedChangeCardProps {
  change: StagedChange
  source: DataSource | undefined
  specialties: Specialty[]
  specialtyByCode: Map<string, Specialty>
  isBusy: boolean
  onApprove: (
    changeId: string,
    payload: {
      reason: string
      newSpecialtyAliases: NewSpecialtyAliasInput[]
    },
  ) => void
  onMerge: (
    changeId: string,
    payload: {
      targetDoctorId: string
      reason: string
      newSpecialtyAliases: NewSpecialtyAliasInput[]
    },
  ) => void
  onReject: (changeId: string, payload: { reason: string }) => void
}

export function StagedChangeCard({
  change,
  source,
  specialties,
  specialtyByCode,
  isBusy,
  onApprove,
  onMerge,
  onReject,
}: StagedChangeCardProps) {
  const [selectedCandidateId, setSelectedCandidateId] = useState<string>(() =>
    change.duplicateCandidates.length > 0
      ? change.duplicateCandidates[0].doctorId
      : '',
  )
  const [aliasSelections, setAliasSelections] = useState<
    Record<string, string>
  >({})
  const [reviewNote, setReviewNote] = useState('')

  const displayName = getStagedChangeDisplayName(change)
  const specialtySummary = getStagedChangeSpecialtySummary(
    change,
    specialtyByCode,
  )
  const changeLabel = formatChangeTypeLabel(change.changeType)
  const statusLabel = formatReviewStatusLabel(change.reviewStatus)
  const comparisonRows = buildComparisonRows(change, specialtyByCode)

  const isPending = change.reviewStatus === 'pending'
  const activeCandidate: DuplicateCandidate | undefined =
    change.duplicateCandidates.find(
      (c) => c.doctorId === selectedCandidateId,
    ) ??
    (change.duplicateCandidates.length > 0
      ? change.duplicateCandidates[0]
      : undefined)
  const canMerge =
    isPending &&
    change.entityType === 'doctor_profile' &&
    Boolean(activeCandidate)

  const newSpecialtyAliases: NewSpecialtyAliasInput[] =
    change.unmappedSpecialtyLabels
      .map((label) => {
        const code = aliasSelections[label]
        return code ? { alias: label, specialtyCode: code } : null
      })
      .filter((item): item is NewSpecialtyAliasInput => item !== null)

  const hasAnySpecialtyForDoctor =
    change.entityType !== 'doctor_profile' ||
    change.resolvedSpecialtyCodes.length > 0 ||
    newSpecialtyAliases.length > 0

  const canApprove = isPending && hasAnySpecialtyForDoctor && !isBusy

  const slmcNumber =
    typeof change.proposedPayload.slmc_number === 'string' &&
    change.proposedPayload.slmc_number.trim()
      ? change.proposedPayload.slmc_number.trim()
      : null

  const sourcePageUrl = getSafeExternalUrl(
    change.proposedPayload.source_url ?? source?.baseUrl,
  )

  const effectiveReason = (fallback: string) => {
    const trimmed = reviewNote.trim()
    return trimmed.length >= 2 ? trimmed : fallback
  }

  return (
    <div className="border-t border-slate-200 bg-slate-100/70 p-5">
      <div className="grid gap-4 lg:grid-cols-12">
        {/* Expanded Variant C Comparison Card */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-8">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h3 className="text-base font-bold text-slate-900">
                {displayName}
              </h3>
              <p className="text-xs text-slate-500">
                {specialtySummary} — {changeLabel}
              </p>
            </div>
            <span
              className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                change.reviewStatus === 'pending'
                  ? 'bg-amber-100 text-amber-800'
                  : change.reviewStatus === 'rejected'
                    ? 'bg-red-100 text-red-800'
                    : 'bg-emerald-100 text-emerald-800'
              }`}
            >
              {statusLabel}
            </span>
          </div>

          {activeCandidate ? (
            <div className="mt-4 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
              <p className="flex items-center gap-1.5 font-semibold">
                <AlertTriangle
                  className="size-4 shrink-0 text-amber-700"
                  aria-hidden="true"
                />
                Possible duplicate of {activeCandidate.canonicalName} (
                {Math.round(activeCandidate.similarity * 100)}% name match)
              </p>
              <p className="mt-1 text-[11px] text-amber-800">
                Use Merge to add this hospital listing to the existing doctor
                profile instead of creating a second entry.
              </p>
              {change.duplicateCandidates.length > 1 ? (
                <div className="mt-2">
                  <label
                    htmlFor={`merge-target-${change.id}`}
                    className="block text-[11px] font-medium text-amber-900"
                  >
                    Select existing doctor to combine with
                  </label>
                  <select
                    id={`merge-target-${change.id}`}
                    value={activeCandidate.doctorId}
                    onChange={(e) => setSelectedCandidateId(e.target.value)}
                    disabled={!isPending}
                    className="mt-1 h-8 w-full rounded-md border border-amber-300 bg-white px-2 text-xs text-slate-900"
                  >
                    {change.duplicateCandidates.map((cand) => (
                      <option key={cand.doctorId} value={cand.doctorId}>
                        {cand.canonicalName} (
                        {Math.round(cand.similarity * 100)}% match)
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}
            </div>
          ) : null}

          {change.unmappedSpecialtyLabels.length > 0 ? (
            <div className="mt-4 rounded-lg border border-teal-200 bg-teal-50/70 p-3.5 text-xs text-teal-950">
              <p className="flex items-center gap-1.5 font-semibold text-teal-900">
                <Tag className="size-3.5 shrink-0" aria-hidden="true" />
                Match unrecognized specialty labels
              </p>
              <p className="mt-1 text-[11px] text-teal-800">
                Choose the closest standard specialty below. Saving this match
                will recognize this wording automatically in future website
                checks.
              </p>
              <div className="mt-3 space-y-2.5">
                {change.unmappedSpecialtyLabels.map((label) => {
                  const selectId = `alias-map-${change.id}-${label}`
                  return (
                    <div
                      key={label}
                      className="grid grid-cols-1 items-center gap-2 sm:grid-cols-12"
                    >
                      <label
                        htmlFor={selectId}
                        className="font-medium text-slate-800 sm:col-span-5"
                      >
                        Match specialty for {label}
                      </label>
                      <select
                        id={selectId}
                        aria-label={`Match specialty for ${label}`}
                        value={aliasSelections[label] ?? ''}
                        disabled={!isPending}
                        onChange={(e) =>
                          setAliasSelections((prev) => ({
                            ...prev,
                            [label]: e.target.value,
                          }))
                        }
                        className="h-8 rounded-md border border-slate-300 bg-white px-2.5 text-xs text-slate-900 sm:col-span-7"
                      >
                        <option value="">Select standard specialty…</option>
                        {specialties.map((spec) => (
                          <option key={spec.code} value={spec.code}>
                            {getSpecialtyName(spec)}
                          </option>
                        ))}
                      </select>
                    </div>
                  )
                })}
              </div>
            </div>
          ) : null}

          {/* Side-by-side / stacked field diff rows */}
          <div className="mt-4 divide-y divide-slate-100">
            {comparisonRows.length > 0 ? (
              comparisonRows.map((row) => (
                <div
                  key={row.key}
                  className="grid grid-cols-12 gap-2 py-2.5 text-xs"
                >
                  <span className="col-span-4 font-medium text-slate-500">
                    {row.label}
                  </span>
                  <div className="col-span-8 space-y-0.5">
                    {row.changed ? (
                      <>
                        {row.currentValue ? (
                          <p className="text-red-700 line-through">
                            {row.currentValue}
                          </p>
                        ) : null}
                        <p className="font-semibold text-emerald-800">
                          {row.incomingValue}
                        </p>
                      </>
                    ) : (
                      <p className="text-slate-700">{row.incomingValue}</p>
                    )}
                  </div>
                </div>
              ))
            ) : (
              <p className="py-3 text-xs text-slate-500">
                No changed fields to compare for this listing.
              </p>
            )}
          </div>

          {isPending ? (
            <div className="mt-4 border-t border-slate-100 pt-3">
              <label
                htmlFor={`review-note-${change.id}`}
                className="block text-[11px] font-medium text-slate-600"
              >
                Review note (optional)
              </label>
              <input
                id={`review-note-${change.id}`}
                type="text"
                value={reviewNote}
                onChange={(e) => setReviewNote(e.target.value)}
                placeholder="Add a short note for the review history…"
                className="mt-1 h-8 w-full rounded-md border border-slate-300 bg-white px-2.5 text-xs text-slate-900 placeholder:text-slate-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600"
              />
            </div>
          ) : change.reviewReason ? (
            <div className="mt-4 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
              <span className="font-medium text-slate-800">Review note: </span>
              {change.reviewReason}
            </div>
          ) : null}
        </div>

        {/* Clean Source Details Panel (Zero DB-role or engineering jargon) */}
        <aside className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 lg:col-span-4">
          <div>
            <h4 className="text-xs font-bold text-slate-500">Source Details</h4>
            <dl className="mt-3 space-y-3 text-xs">
              <div>
                <dt className="text-slate-400">Hospital website</dt>
                <dd className="font-medium text-slate-800">
                  {source?.name ?? 'Approved hospital directory'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-400">Last checked</dt>
                <dd className="text-slate-800">
                  {formatTimestamp(change.createdAt)}
                </dd>
              </div>
              {change.entityType === 'doctor_profile' ? (
                <div>
                  <dt className="text-slate-400">SLMC Registration</dt>
                  <dd className="font-medium text-slate-800">
                    {slmcNumber ?? 'Not listed on hospital page'}
                  </dd>
                </div>
              ) : null}
              {sourcePageUrl ? (
                <div>
                  <dt className="text-slate-400">Original listing</dt>
                  <dd className="mt-1">
                    <a
                      href={sourcePageUrl}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="inline-flex items-center gap-1 font-medium text-teal-700 hover:underline"
                    >
                      View hospital webpage
                      <ExternalLink className="size-3" aria-hidden="true" />
                    </a>
                  </dd>
                </div>
              ) : null}
            </dl>
          </div>
        </aside>
      </div>

      {/* 3-Column Reject / Merge / Approve & Publish Action Bar with light-card hover tooltips */}
      <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
        <Tooltip>
          <TooltipTrigger asChild>
            <span className="flex w-full">
              <button
                type="button"
                disabled={!isPending || isBusy}
                onClick={() =>
                  onReject(change.id, {
                    reason: effectiveReason('Declined during directory review'),
                  })
                }
                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-red-300 bg-white py-2.5 text-xs font-semibold text-red-700 transition-colors hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <X className="size-4" aria-hidden="true" />
                Reject
              </button>
            </span>
          </TooltipTrigger>
          <TooltipContent
            side="top"
            sideOffset={8}
            className={LIGHT_TOOLTIP_CLASS}
          >
            <div className="space-y-1 text-left">
              <p className="text-xs font-semibold text-red-700">
                Decline this update
              </p>
              <p className="text-[11px] leading-relaxed text-slate-600">
                Ignores this incoming update and leaves the public doctor
                directory unchanged. Your decision is saved in the review
                history.
              </p>
            </div>
          </TooltipContent>
        </Tooltip>

        <Tooltip>
          <TooltipTrigger asChild>
            <span className="flex w-full">
              <button
                type="button"
                disabled={!canMerge || isBusy}
                onClick={() => {
                  if (!activeCandidate) return
                  onMerge(change.id, {
                    targetDoctorId: activeCandidate.doctorId,
                    reason: effectiveReason(
                      `Combined with existing profile for ${activeCandidate.canonicalName}`,
                    ),
                    newSpecialtyAliases,
                  })
                }}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-amber-600 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-amber-700 disabled:cursor-not-allowed disabled:opacity-35"
              >
                <GitMerge className="size-4" aria-hidden="true" />
                {activeCandidate
                  ? `Merge with ${activeCandidate.canonicalName}`
                  : 'Merge Duplicate'}
              </button>
            </span>
          </TooltipTrigger>
          <TooltipContent
            side="top"
            sideOffset={8}
            className={LIGHT_TOOLTIP_CLASS}
          >
            <div className="space-y-1 text-left">
              <p className="text-xs font-semibold text-amber-800">
                {activeCandidate
                  ? `Combine with ${activeCandidate.canonicalName}`
                  : 'Combine Duplicate (Not Available)'}
              </p>
              <p className="text-[11px] leading-relaxed text-slate-600">
                {activeCandidate
                  ? `Adds this hospital and clinic schedule to ${activeCandidate.canonicalName}'s existing profile instead of creating a duplicate doctor listing.`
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
                disabled={!canApprove}
                onClick={() =>
                  onApprove(change.id, {
                    reason: effectiveReason(
                      'Approved and published during directory review',
                    ),
                    newSpecialtyAliases,
                  })
                }
                className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-teal-700 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Check className="size-4" aria-hidden="true" />
                Approve &amp; Publish
              </button>
            </span>
          </TooltipTrigger>
          <TooltipContent
            side="top"
            sideOffset={8}
            className={LIGHT_TOOLTIP_CLASS}
          >
            <div className="space-y-1 text-left">
              <p className="text-xs font-semibold text-teal-800">
                Publish to doctor directory
              </p>
              <p className="text-[11px] leading-relaxed text-slate-600">
                {!hasAnySpecialtyForDoctor
                  ? 'Select a standard specialty for the unrecognized label above before publishing this doctor.'
                  : change.changeType === 'new'
                    ? 'Adds this doctor to the public directory marked as "Not yet verified" and shown below verified doctors.'
                    : activeCandidate
                      ? 'Creates a separate new doctor listing instead of combining with the existing profile. Use Merge if this is the same doctor.'
                      : 'Updates this doctor’s public profile and clinic schedule in the directory right away.'}
              </p>
            </div>
          </TooltipContent>
        </Tooltip>
      </div>
    </div>
  )
}
