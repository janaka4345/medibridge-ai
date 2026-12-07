import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  FilePlus2,
  Lock,
  Rocket,
  Send,
  ShieldCheck,
} from 'lucide-react'
import { useMemo, useState } from 'react'

import {
  activateRuleset,
  approveRuleset,
  createRulesetDraft,
  fetchClinicalRulesets,
  fetchRulesetAuditLogs,
  submitRulesetForReview,
} from './api'
import { DraftEditorDialog } from './draft-editor-dialog'
import { RulesetDetailTabs } from './ruleset-detail-tabs'
import type { DetailTab } from './ruleset-detail-tabs'
import {
  CANONICAL_SPECIALTY_FALLBACKS,
  formatRulesetStatusLabel,
  formatTimestamp,
  getLifecyclePermissions,
  getRulesetStatusBadgeClass,
  suggestNextVersion,
} from './ruleset-model'
import type { ClinicalRulesetPayload, ClinicalRulesetRecord } from './types'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Spinner } from '@/components/ui/spinner'
import { useIdentity } from '@/features/auth/auth-provider'
import { fetchSpecialties } from '@/features/directory/api'
import { ApiError } from '@/lib/api-client'
import { useRuntimeConfig } from '@/lib/runtime-config'

function formatApiError(error: unknown): string {
  if (error instanceof ApiError) {
    if (
      error.status === 403 &&
      error.message.toLowerCase().includes('cannot approve')
    ) {
      return 'You created this draft version. Another qualified clinical reviewer must review and approve it before it can go live.'
    }
    return error.message
  }
  if (error instanceof Error) {
    return error.message
  }
  return 'Something went wrong while contacting the clinical governance service.'
}

export function ClinicalGovernanceWorkbench() {
  const queryClient = useQueryClient()
  const { me } = useIdentity()
  const runtimeConfigQuery = useRuntimeConfig()

  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [baselineId, setBaselineId] = useState<string>('')
  const [activeTab, setActiveTab] = useState<DetailTab>('rules')
  const [transitionNote, setTransitionNote] = useState('')
  const [notice, setNotice] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [draftDialogOpen, setDraftDialogOpen] = useState(false)
  const [draftError, setDraftError] = useState<string | null>(null)

  const rulesetsQuery = useQuery({
    queryKey: ['clinical-governance', 'rulesets'],
    queryFn: fetchClinicalRulesets,
  })

  const specialtiesQuery = useQuery({
    queryKey: ['catalog', 'specialties'],
    queryFn: fetchSpecialties,
  })

  const rulesets = rulesetsQuery.data ?? []

  const selected: ClinicalRulesetRecord | null = useMemo(() => {
    if (rulesets.length === 0) return null
    if (selectedId) {
      const found = rulesets.find((item) => item.id === selectedId)
      if (found) return found
    }
    return rulesets[0]
  }, [rulesets, selectedId])

  const activeRuleset = useMemo(
    () => rulesets.find((item) => item.isActive) ?? null,
    [rulesets],
  )

  const effectiveBaselineId = useMemo(() => {
    if (!selected) return ''
    if (baselineId && baselineId !== selected.id) {
      return baselineId
    }
    if (activeRuleset && activeRuleset.id !== selected.id) {
      return activeRuleset.id
    }
    const other = rulesets.find((item) => item.id !== selected.id)
    return other?.id ?? ''
  }, [selected, baselineId, activeRuleset, rulesets])

  const auditLogsQuery = useQuery({
    queryKey: ['clinical-governance', 'audit-logs', selected?.id],
    queryFn: () => fetchRulesetAuditLogs(selected!.id),
    enabled: Boolean(selected?.id),
  })

  const specialtyOptions = useMemo(() => {
    const fromCatalog = (specialtiesQuery.data ?? []).map((spec) => ({
      code: spec.code,
      name: spec.nameI18n.en ?? spec.code,
    }))
    return fromCatalog.length > 0 ? fromCatalog : CANONICAL_SPECIALTY_FALLBACKS
  }, [specialtiesQuery.data])

  const specialtyNameByCode = useMemo(
    () => new Map(specialtyOptions.map((item) => [item.code, item.name])),
    [specialtyOptions],
  )

  const invalidateGovernance = () => {
    void queryClient.invalidateQueries({ queryKey: ['clinical-governance'] })
  }

  const createDraftMutation = useMutation({
    mutationFn: async ({
      payload,
      changeSummary,
    }: {
      payload: ClinicalRulesetPayload
      changeSummary: string
    }) => createRulesetDraft({ payload, changeSummary }),
    onSuccess: (created) => {
      setDraftDialogOpen(false)
      setDraftError(null)
      setErrorMessage(null)
      setSelectedId(created.id)
      setActiveTab('diff')
      setNotice(
        `Saved draft Version ${created.version}. Review the comparison below and submit it for peer review when ready.`,
      )
      invalidateGovernance()
    },
    onError: (err) => {
      setDraftError(formatApiError(err))
    },
  })

  const transitionMutation = useMutation({
    mutationFn: async ({
      action,
      ruleset,
    }: {
      action: 'submit' | 'approve' | 'activate'
      ruleset: ClinicalRulesetRecord
    }) => {
      const body = { reason: transitionNote.trim() || null }
      if (action === 'submit') return submitRulesetForReview(ruleset.id, body)
      if (action === 'approve') return approveRuleset(ruleset.id, body)
      return activateRuleset(ruleset.id, body)
    },
    onSuccess: (updated, { action }) => {
      setTransitionNote('')
      setErrorMessage(null)
      if (action === 'submit') {
        setNotice(
          `Version ${updated.version} has been submitted for clinical peer review. Another clinical reviewer can now inspect and approve it.`,
        )
      } else if (action === 'approve') {
        setNotice(
          `Version ${updated.version} is now approved. You can make it live for patients when ready.`,
        )
      } else {
        setNotice(
          `Version ${updated.version} is now live for all patient consultations. The previous active version has been archived.`,
        )
      }
      invalidateGovernance()
    },
    onError: (err) => {
      setErrorMessage(formatApiError(err))
    },
  })

  const lifecycle = getLifecyclePermissions(selected, me?.userId)
  const devDraftModeActive = Boolean(
    runtimeConfigQuery.data?.features.devAllowDraft,
  )
  const activeIsUnreviewedDraft = activeRuleset?.status === 'draft'
  const showDraftWatermark = devDraftModeActive || activeIsUnreviewedDraft

  const isMutating = transitionMutation.isPending
  const pendingAction = isMutating ? transitionMutation.variables.action : null

  const suggestedVersion = useMemo(
    () => suggestNextVersion(rulesets.map((r) => r.version)),
    [rulesets],
  )

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 px-6 py-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Clinical Guidance Governance
          </h1>
          <p className="text-sm text-muted-foreground">
            Review, draft, compare, and publish Sri Lanka emergency safety
            rules, symptom-to-specialty mappings, and patient guidance messages.
          </p>
        </div>

        <Button
          type="button"
          onClick={() => {
            setDraftError(null)
            setDraftDialogOpen(true)
          }}
          disabled={!selected}
        >
          <FilePlus2 className="mr-1.5 size-4" aria-hidden="true" />
          New Draft Version
        </Button>
      </header>

      {showDraftWatermark ? (
        <div
          role="note"
          data-testid="dev-draft-mode-watermark"
          className="flex items-start gap-3 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-950"
        >
          <AlertTriangle
            className="mt-0.5 size-4 shrink-0 text-amber-700"
            aria-hidden="true"
          />
          <div>
            <p className="font-semibold">
              Preview Draft Mode Active (Non-Production Environment)
            </p>
            <p className="text-xs text-amber-900">
              {activeIsUnreviewedDraft
                ? `Currently active guidance (Version ${activeRuleset.version}) is an unreviewed preview draft. Approve and activate a peer-reviewed version to replace it.`
                : 'This test environment permits preview drafts when no approved clinical guidance is live. Live patient environments strictly require peer-approved guidance.'}
            </p>
          </div>
        </div>
      ) : null}

      {notice ? (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
        >
          <CheckCircle2 className="size-4 shrink-0" aria-hidden="true" />
          <span>{notice}</span>
        </div>
      ) : null}

      {errorMessage ? (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
          <span>{errorMessage}</span>
        </div>
      ) : null}

      {rulesetsQuery.isLoading ? (
        <div className="flex items-center gap-2 py-12 text-sm text-muted-foreground">
          <Spinner />
          <span>Loading clinical guidance versions...</span>
        </div>
      ) : rulesetsQuery.isError ? (
        <Card className="border-destructive/30">
          <CardHeader>
            <CardTitle className="text-base text-destructive">
              Unable to load clinical guidance versions
            </CardTitle>
            <CardDescription>
              {formatApiError(rulesetsQuery.error)}
            </CardDescription>
          </CardHeader>
        </Card>
      ) : rulesets.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <ClipboardCheck className="size-4" aria-hidden="true" />
              No Clinical Guidance Versions Found
            </CardTitle>
            <CardDescription>
              No clinical guidance versions have been seeded yet in this
              environment.
            </CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          <aside
            aria-label="Clinical guidance versions"
            className="space-y-3 lg:col-span-4"
          >
            <h2 className="text-sm font-semibold text-foreground">
              Guidance Versions ({rulesets.length})
            </h2>

            <div className="space-y-2">
              {rulesets.map((item) => {
                const isSelected = selected?.id === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    data-testid={`ruleset-version-item-${item.version}`}
                    aria-current={isSelected ? 'true' : undefined}
                    onClick={() => {
                      setSelectedId(item.id)
                      setErrorMessage(null)
                    }}
                    className={`w-full rounded-lg border p-3.5 text-left transition-colors ${
                      isSelected
                        ? 'border-primary bg-primary/5 ring-1 ring-primary/20'
                        : 'border-border bg-card hover:bg-muted/40'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-foreground">
                        Version {item.version}
                      </span>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge
                          variant="outline"
                          className={getRulesetStatusBadgeClass(item.status)}
                        >
                          {formatRulesetStatusLabel(item.status)}
                        </Badge>
                        {item.isActive ? (
                          <Badge className="bg-emerald-600 text-white">
                            Active
                          </Badge>
                        ) : null}
                      </div>
                    </div>

                    {item.changeSummary ? (
                      <p className="mt-1.5 line-clamp-2 text-xs text-muted-foreground">
                        {item.changeSummary}
                      </p>
                    ) : null}

                    <p className="mt-2 text-[11px] text-muted-foreground">
                      Created {formatTimestamp(item.createdAt)}
                    </p>
                  </button>
                )
              })}
            </div>
          </aside>

          {selected ? (
            <section className="space-y-5 lg:col-span-8">
              <Card>
                <CardHeader className="space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <CardTitle className="text-xl">
                          Version {selected.version}
                        </CardTitle>
                        <Badge
                          variant="outline"
                          className={getRulesetStatusBadgeClass(
                            selected.status,
                          )}
                        >
                          {formatRulesetStatusLabel(selected.status)}
                        </Badge>
                        {selected.isActive ? (
                          <Badge className="bg-emerald-600 text-white">
                            Currently Live
                          </Badge>
                        ) : null}
                      </div>
                      <CardDescription>
                        {selected.changeSummary ||
                          'Versioned Sri Lanka emergency rules, specialty mappings, and patient guidance.'}
                      </CardDescription>
                    </div>
                  </div>

                  <div className="grid gap-2 rounded-lg border border-border bg-muted/20 p-3 text-xs text-muted-foreground sm:grid-cols-3">
                    <div>
                      <span className="block font-medium text-foreground">
                        Created
                      </span>
                      <span>{formatTimestamp(selected.createdAt)}</span>
                    </div>
                    <div>
                      <span className="block font-medium text-foreground">
                        Submitted for Review
                      </span>
                      <span>{formatTimestamp(selected.submittedAt)}</span>
                    </div>
                    <div>
                      <span className="block font-medium text-foreground">
                        Approved / Live
                      </span>
                      <span>
                        {selected.activatedAt
                          ? formatTimestamp(selected.activatedAt)
                          : formatTimestamp(selected.approvedAt)}
                      </span>
                    </div>
                  </div>
                </CardHeader>

                <CardContent className="space-y-4">
                  <div
                    data-testid="lifecycle-action-bar"
                    className="space-y-3 rounded-lg border border-border bg-muted/30 p-4"
                  >
                    {lifecycle.isSelfApprovalBlocked ? (
                      <div
                        role="note"
                        data-testid="self-approval-blocked-notice"
                        className="flex items-start gap-2.5 rounded-md border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950"
                      >
                        <Lock
                          className="mt-0.5 size-4 shrink-0 text-amber-700"
                          aria-hidden="true"
                        />
                        <div>
                          <p className="font-semibold">
                            Second Clinical Reviewer Required
                          </p>
                          <p className="mt-0.5 text-amber-900">
                            You created this draft version. To protect patient
                            safety, a different clinical reviewer must review
                            and approve it before it can be activated.
                          </p>
                        </div>
                      </div>
                    ) : null}

                    {selected.status === 'draft' ||
                    selected.status === 'in_review' ||
                    selected.status === 'approved' ? (
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                        <Input
                          aria-label="Clinical review note"
                          value={transitionNote}
                          onChange={(event) =>
                            setTransitionNote(event.target.value)
                          }
                          placeholder="Optional note for the permanent governance history"
                          className="flex-1 bg-background"
                          disabled={isMutating}
                        />

                        <div className="flex flex-wrap items-center gap-2">
                          {selected.status === 'draft' ? (
                            <Button
                              type="button"
                              disabled={!lifecycle.canSubmit || isMutating}
                              onClick={() =>
                                transitionMutation.mutate({
                                  action: 'submit',
                                  ruleset: selected,
                                })
                              }
                            >
                              <Send
                                className="mr-1.5 size-3.5"
                                aria-hidden="true"
                              />
                              {pendingAction === 'submit'
                                ? 'Submitting...'
                                : 'Submit for Review'}
                            </Button>
                          ) : null}

                          {selected.status === 'in_review' ? (
                            <Button
                              type="button"
                              disabled={!lifecycle.canApprove || isMutating}
                              onClick={() =>
                                transitionMutation.mutate({
                                  action: 'approve',
                                  ruleset: selected,
                                })
                              }
                            >
                              <ShieldCheck
                                className="mr-1.5 size-3.5"
                                aria-hidden="true"
                              />
                              {pendingAction === 'approve'
                                ? 'Approving...'
                                : 'Approve Version'}
                            </Button>
                          ) : null}

                          {selected.status === 'approved' ? (
                            <Button
                              type="button"
                              disabled={!lifecycle.canActivate || isMutating}
                              onClick={() =>
                                transitionMutation.mutate({
                                  action: 'activate',
                                  ruleset: selected,
                                })
                              }
                            >
                              <Rocket
                                className="mr-1.5 size-3.5"
                                aria-hidden="true"
                              />
                              {pendingAction === 'activate'
                                ? 'Activating...'
                                : 'Activate (Make Live)'}
                            </Button>
                          ) : null}
                        </div>
                      </div>
                    ) : (
                      <p className="text-xs text-muted-foreground">
                        {selected.status === 'active'
                          ? 'This version is currently live for patients. Create a new draft version to propose clinical updates.'
                          : 'This archived version is kept as a read-only historical record.'}
                      </p>
                    )}
                  </div>

                  <RulesetDetailTabs
                    selected={selected}
                    allRulesets={rulesets}
                    activeTab={activeTab}
                    onTabChange={setActiveTab}
                    baselineId={effectiveBaselineId}
                    onBaselineChange={setBaselineId}
                    specialtyNameByCode={specialtyNameByCode}
                    auditLogs={auditLogsQuery.data ?? []}
                    auditLoading={auditLogsQuery.isLoading}
                    auditError={
                      auditLogsQuery.isError
                        ? formatApiError(auditLogsQuery.error)
                        : null
                    }
                  />
                </CardContent>
              </Card>
            </section>
          ) : null}
        </div>
      )}

      {selected && draftDialogOpen ? (
        <DraftEditorDialog
          key={`${selected.id}-${suggestedVersion}`}
          open={draftDialogOpen}
          onOpenChange={setDraftDialogOpen}
          basePayload={selected.payload}
          suggestedVersion={suggestedVersion}
          specialtyOptions={specialtyOptions}
          isSaving={createDraftMutation.isPending}
          errorMessage={draftError}
          onSubmitDraft={(payload, changeSummary) =>
            createDraftMutation.mutate({ payload, changeSummary })
          }
        />
      ) : null}
    </main>
  )
}
