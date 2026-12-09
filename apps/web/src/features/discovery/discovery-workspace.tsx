import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import {
  AlertTriangle,
  ArrowRight,
  History,
  MessageSquarePlus,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import {
  deleteDiscoveryThread,
  fetchDiscoveryThreadDetail,
  fetchDiscoveryThreads,
  fetchSavedDoctors,
  patchDiscoveryIntakeStream,
  removeSavedDoctorBookmark,
  saveDoctorBookmark,
  sendDiscoveryMessageStream,
} from './api'
import { EmergencyTakeover } from './emergency-takeover'
import { GuestTransferBanner } from './guest-transfer-banner'
import { HealthSummaryCard } from './health-summary-card'
import { ShortlistCard } from './shortlist-card'
import {
  DISCOVERY_SAVED_DOCTORS_QUERY_KEY,
  DISCOVERY_THREADS_QUERY_KEY,
  EMPTY_INTAKE,
  generateUuidV7,
} from './types'
import type {
  ChatMessage,
  DegradedCardPayload,
  DiscoveryIntake,
  IntakeCardPayload,
  IntakeEditPatch,
  SafetyCardPayload,
  ShortlistCardPayload,
  SpecialtiesCardPayload,
  StatusPayload,
  ThreadDetailResponse,
} from './types'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { useIdentity } from '@/features/auth/auth-provider'
import { ExternalRedirectModal } from '@/features/directory/external-redirect-modal'
import type { ExternalRedirectTarget } from '@/features/directory/types'
import { ApiError } from '@/lib/api-client'

const STARTER_PROMPTS = [
  'Itchy skin rash in Colombo for 3 days',
  'Recurring migraine headaches for 1 week',
  'Persistent knee joint pain in Kandy',
] as const

const MAX_CLARIFICATION_TURNS = 2

function toPlainEnglishStreamError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 428) {
      return 'Please confirm the notices at the top of the page before continuing.'
    }
    if (err.status === 429) {
      return 'You have reached the temporary message limit. Please wait a moment or browse the Doctor & Hospital Directory directly.'
    }
    if (err.status === 401 || err.status === 403) {
      return 'Your session has expired. Please refresh the page or sign in again.'
    }
  }
  return 'We could not reach our guided assistant right now. Please try again in a moment or use the Doctor & Hospital Directory.'
}

function hydrateThreadMessages(
  detail: ThreadDetailResponse,
): Array<ChatMessage> {
  const result: Array<ChatMessage> = []
  for (const turn of detail.turns) {
    if (turn.entryMode === 'message' && turn.userMessage.trim()) {
      result.push({
        id: `${turn.id}-user`,
        role: 'patient',
        text: turn.userMessage,
        entryMode: 'message',
        createdAt: turn.createdAt,
      })
    }
    if (turn.assistantText.trim()) {
      result.push({
        id: `${turn.id}-assistant`,
        role: 'assistant',
        text: turn.assistantText,
        entryMode: turn.entryMode,
        createdAt: turn.createdAt,
      })
    }
  }
  return result
}

interface DiscoveryWorkspaceProps {
  initialThreadId?: string
}

export function DiscoveryWorkspace({
  initialThreadId,
}: DiscoveryWorkspaceProps) {
  const {
    me,
    isLoading: isIdentityLoading,
    isError: isIdentityError,
    isGuest,
    isAuthenticated,
    isClerkSignedIn,
    canAccessPatientContent,
    canAccessSavedHistory,
    refreshIdentity,
    signOut,
  } = useIdentity()
  const queryClient = useQueryClient()

  const [threadId, setThreadId] = useState<string>(
    () => initialThreadId || generateUuidV7(),
  )
  const [hasTurns, setHasTurns] = useState(Boolean(initialThreadId))
  const [messages, setMessages] = useState<Array<ChatMessage>>([])
  const [draftMessage, setDraftMessage] = useState('')
  const [intake, setIntake] = useState<DiscoveryIntake>(EMPTY_INTAKE)
  const [clarificationTurnsUsed, setClarificationTurnsUsed] = useState(0)
  const [safety, setSafety] = useState<SafetyCardPayload | null>(null)
  const [specialties, setSpecialties] = useState<SpecialtiesCardPayload | null>(
    null,
  )
  const [shortlist, setShortlist] = useState<ShortlistCardPayload | null>(null)
  const [degraded, setDegraded] = useState<DegradedCardPayload | null>(null)
  const [statusNotice, setStatusNotice] = useState<StatusPayload | null>(null)
  const [selectedSpecialtyCode, setSelectedSpecialtyCode] = useState<
    string | null
  >(null)
  const [isStreaming, setIsStreaming] = useState(false)
  const [isUpdatingIntake, setIsUpdatingIntake] = useState(false)
  const [streamError, setStreamError] = useState<string | null>(null)
  const [isClarifyingEmergency, setIsClarifyingEmergency] = useState(false)
  const [showHistorySidebar, setShowHistorySidebar] = useState(false)
  const [redirectTarget, setRedirectTarget] =
    useState<ExternalRedirectTarget | null>(null)

  const abortRef = useRef<AbortController | null>(null)
  const chatEndRef = useRef<HTMLDivElement | null>(null)

  const hasConsented = Boolean(me?.consent.isAccepted)
  const hasIdentityError = !isIdentityLoading && (isIdentityError || !me)
  const needsConsentConfirmation =
    !isIdentityLoading && !hasIdentityError && !hasConsented
  const isEmergencyActive =
    safety?.outcome === 'emergency' && !isClarifyingEmergency

  // Signed-in Patient: thread history & saved doctors
  const threadsQuery = useQuery({
    queryKey: DISCOVERY_THREADS_QUERY_KEY,
    queryFn: fetchDiscoveryThreads,
    enabled: canAccessSavedHistory,
    staleTime: 30_000,
  })

  const savedDoctorsQuery = useQuery({
    queryKey: DISCOVERY_SAVED_DOCTORS_QUERY_KEY,
    queryFn: fetchSavedDoctors,
    enabled: canAccessSavedHistory,
    staleTime: 30_000,
  })

  const savedDoctorIds = useMemo(() => {
    return new Set((savedDoctorsQuery.data ?? []).map((item) => item.doctorId))
  }, [savedDoctorsQuery.data])

  const toggleSaveMutation = useMutation({
    mutationFn: async ({
      doctorId,
      currentlySaved,
    }: {
      doctorId: string
      currentlySaved: boolean
    }) => {
      if (currentlySaved) {
        await removeSavedDoctorBookmark(doctorId)
      } else {
        await saveDoctorBookmark(doctorId)
      }
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: DISCOVERY_SAVED_DOCTORS_QUERY_KEY,
      })
    },
  })

  const deleteThreadMutation = useMutation({
    mutationFn: deleteDiscoveryThread,
    onSuccess: async (_data, deletedId) => {
      await queryClient.invalidateQueries({
        queryKey: DISCOVERY_THREADS_QUERY_KEY,
      })
      if (deletedId === threadId) {
        handleStartNewConversation()
      }
    },
  })

  const loadThread = useCallback(async (targetThreadId: string) => {
    abortRef.current?.abort()
    setStreamError(null)
    try {
      const detail = await fetchDiscoveryThreadDetail(targetThreadId)
      setThreadId(detail.id)
      setMessages(hydrateThreadMessages(detail))
      setHasTurns(detail.turns.length > 0)
      const latestTurn = detail.turns.at(-1)
      if (latestTurn) {
        setSafety(latestTurn.safety)
        setIntake(latestTurn.intake.intake)
        setClarificationTurnsUsed(latestTurn.intake.clarification_turns_used)
        setSpecialties(latestTurn.specialties)
        setShortlist(latestTurn.shortlist)
        setDegraded(latestTurn.degraded)
      } else {
        setSafety(null)
        setIntake(EMPTY_INTAKE)
        setClarificationTurnsUsed(0)
        setSpecialties(null)
        setShortlist(null)
        setDegraded(null)
      }
      setSelectedSpecialtyCode(null)
      setIsClarifyingEmergency(false)
      setStatusNotice(null)
    } catch {
      setStreamError(
        'Could not load that conversation right now. Please try again.',
      )
    }
  }, [])

  useEffect(() => {
    if (initialThreadId && canAccessSavedHistory) {
      void loadThread(initialThreadId)
    }
  }, [initialThreadId, canAccessSavedHistory, loadThread])

  useEffect(() => {
    if (typeof chatEndRef.current?.scrollIntoView === 'function') {
      chatEndRef.current.scrollIntoView({
        behavior: 'smooth',
        block: 'nearest',
      })
    }
  }, [messages.length, statusNotice?.label])

  useEffect(() => {
    return () => {
      abortRef.current?.abort()
    }
  }, [])

  function handleStartNewConversation() {
    abortRef.current?.abort()
    setThreadId(generateUuidV7())
    setHasTurns(false)
    setMessages([])
    setDraftMessage('')
    setIntake(EMPTY_INTAKE)
    setClarificationTurnsUsed(0)
    setSafety(null)
    setSpecialties(null)
    setShortlist(null)
    setDegraded(null)
    setStatusNotice(null)
    setSelectedSpecialtyCode(null)
    setIsStreaming(false)
    setIsUpdatingIntake(false)
    setStreamError(null)
    setIsClarifyingEmergency(false)
  }

  async function runTurnStream(
    kind: 'message' | 'intake_edit',
    payload: { message?: string; patch?: IntakeEditPatch },
  ) {
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller

    const assistantMsgId = `assistant-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
    let assistantMsgAdded = false

    setStreamError(null)
    setDegraded(null)
    setIsStreaming(true)
    if (kind === 'intake_edit') {
      setIsUpdatingIntake(true)
    } else {
      setIsClarifyingEmergency(false)
    }

    const handlers = {
      onStatus: (status: StatusPayload) => {
        setStatusNotice(status)
      },
      onSafety: (nextSafety: SafetyCardPayload) => {
        setSafety(nextSafety)
        if (nextSafety.outcome === 'emergency') {
          setShortlist(null)
          setSpecialties(null)
          setSelectedSpecialtyCode(null)
          setIsClarifyingEmergency(false)
        }
      },
      onIntake: (nextIntake: IntakeCardPayload) => {
        setIntake(nextIntake.intake)
        setClarificationTurnsUsed(nextIntake.clarification_turns_used)
      },
      onSpecialties: (nextSpecialties: SpecialtiesCardPayload) => {
        setSpecialties(nextSpecialties)
        setSelectedSpecialtyCode(null)
      },
      onShortlist: (nextShortlist: ShortlistCardPayload) => {
        setShortlist(nextShortlist)
      },
      onDegraded: (nextDegraded: DegradedCardPayload) => {
        setDegraded(nextDegraded)
      },
      onTextDelta: (delta: string) => {
        if (!delta) return
        if (!assistantMsgAdded) {
          assistantMsgAdded = true
          setMessages((prev) => [
            ...prev,
            {
              id: assistantMsgId,
              role: 'assistant',
              text: delta,
              entryMode: kind,
              createdAt: new Date().toISOString(),
            },
          ])
        } else {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantMsgId ? { ...m, text: m.text + delta } : m,
            ),
          )
        }
      },
      onDone: () => {
        setStatusNotice(null)
      },
    }

    try {
      if (kind === 'message') {
        await sendDiscoveryMessageStream(
          threadId,
          payload.message ?? '',
          handlers,
          controller.signal,
        )
      } else {
        await patchDiscoveryIntakeStream(
          threadId,
          payload.patch ?? {},
          handlers,
          controller.signal,
        )
      }
      setHasTurns(true)
      if (canAccessSavedHistory) {
        void queryClient.invalidateQueries({
          queryKey: DISCOVERY_THREADS_QUERY_KEY,
        })
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        return
      }
      setStreamError(toPlainEnglishStreamError(err))
    } finally {
      setIsStreaming(false)
      setIsUpdatingIntake(false)
      setStatusNotice(null)
    }
  }

  function handleSendMessage(overrideText?: string) {
    const text = (overrideText ?? draftMessage).trim()
    if (!text || isStreaming || !hasConsented || isEmergencyActive) {
      return
    }
    setDraftMessage('')
    setMessages((prev) => [
      ...prev,
      {
        id: `patient-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        role: 'patient',
        text,
        entryMode: 'message',
        createdAt: new Date().toISOString(),
      },
    ])
    void runTurnStream('message', { message: text })
  }

  function handleSubmitIntakePatch(patch: IntakeEditPatch) {
    if (isStreaming || !hasConsented || !hasTurns) {
      return
    }
    void runTurnStream('intake_edit', { patch })
  }

  const allDoctors = shortlist?.doctors ?? []
  const visibleDoctors = useMemo(() => {
    if (!selectedSpecialtyCode) {
      return allDoctors
    }
    return allDoctors.filter((doc) =>
      doc.specialty_codes.includes(selectedSpecialtyCode),
    )
  }, [allDoctors, selectedSpecialtyCode])

  const degradedDirectorySearch = useMemo(() => {
    const primarySpecialty =
      degraded?.suggested_specialty_codes[0] ||
      specialties?.items.find((item) => !item.is_fallback)?.specialty_code ||
      undefined
    const district =
      degraded?.suggested_district || intake.district || undefined
    return {
      specialty: primarySpecialty,
      district,
    }
  }, [degraded, intake.district, specialties])

  if (!canAccessPatientContent && isAuthenticated) {
    return (
      <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center gap-4 px-6 py-12">
        <div className="rounded-xl border border-border bg-card p-6 text-sm text-muted-foreground">
          <h1 className="text-lg font-semibold text-foreground">
            Doctor Discovery Unavailable for This Role
          </h1>
          <p className="mt-2">
            Your account is configured for platform operations and does not have
            access to patient consultation conversations. You can still browse
            the public{' '}
            <Link
              to="/directory"
              className="font-medium text-primary underline"
            >
              Doctor &amp; Hospital Directory
            </Link>
            .
          </p>
        </div>
      </main>
    )
  }

  return (
    <main className="flex flex-1 flex-col bg-muted/30">
      {/* Compact Workspace Sub-header */}
      <div className="border-b border-border bg-background px-4 py-2.5 sm:px-6">
        <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-base font-semibold tracking-tight text-foreground">
              MediBridge AI
            </h1>
            <span
              className="hidden h-4 w-px bg-border sm:inline-block"
              aria-hidden="true"
            />
            <span className="text-xs text-muted-foreground">
              Find a Doctor &amp; Clinic Schedules · Sri Lanka
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 text-xs">
            <span className="text-muted-foreground">
              Information guide only · Emergencies:{' '}
              <strong className="font-semibold text-destructive">
                Call 1990 (Suwa Seriya)
              </strong>
            </span>

            {isGuest ? (
              <span className="rounded-md bg-muted px-2 py-1 font-medium text-muted-foreground">
                Guest visit · Clears after 24 hours
              </span>
            ) : null}

            {canAccessSavedHistory ? (
              <div className="flex items-center gap-1.5">
                <Button
                  type="button"
                  variant="outline"
                  size="xs"
                  onClick={() => setShowHistorySidebar((prev) => !prev)}
                >
                  <History className="mr-1 size-3.5" aria-hidden="true" />
                  {showHistorySidebar ? 'Hide History' : 'History'}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="xs"
                  onClick={handleStartNewConversation}
                >
                  <MessageSquarePlus
                    className="mr-1 size-3.5"
                    aria-hidden="true"
                  />
                  New Chat
                </Button>
              </div>
            ) : null}
          </div>
        </div>
      </div>

      {/* Main Split Consultation Body */}
      <div className="mx-auto flex w-full max-w-7xl flex-1">
        {/* Optional Signed-In History Sidebar */}
        {canAccessSavedHistory && showHistorySidebar ? (
          <aside
            aria-label="Conversation History"
            className="w-64 shrink-0 border-r border-border bg-background p-4"
          >
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-xs font-semibold text-foreground">
                Saved Conversations
              </h2>
              <Link
                to="/history"
                className="text-[11px] font-medium text-primary hover:underline"
              >
                View all
              </Link>
            </div>

            <div className="mt-3 space-y-1.5">
              {threadsQuery.isLoading ? (
                <div className="flex items-center gap-2 py-4 text-xs text-muted-foreground">
                  <Spinner className="size-3.5" />
                  Loading…
                </div>
              ) : (threadsQuery.data ?? []).length === 0 ? (
                <p className="py-3 text-xs text-muted-foreground">
                  Your saved conversations will appear here.
                </p>
              ) : (
                (threadsQuery.data ?? []).map((item) => (
                  <div
                    key={item.id}
                    className={`group flex items-center justify-between gap-1 rounded-lg px-2.5 py-2 text-xs transition-colors ${
                      item.id === threadId
                        ? 'bg-primary/10 font-medium text-foreground'
                        : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => void loadThread(item.id)}
                      className="min-w-0 flex-1 truncate text-left"
                    >
                      {item.title || 'Doctor Discovery Conversation'}
                    </button>
                    <button
                      type="button"
                      aria-label="Delete conversation"
                      onClick={() => deleteThreadMutation.mutate(item.id)}
                      className="shrink-0 opacity-60 transition-opacity hover:text-destructive hover:opacity-100"
                    >
                      <Trash2 className="size-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))
              )}
            </div>

            <div className="mt-5 border-t border-border pt-3">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-foreground">
                  Saved Doctors
                </span>
                <span className="text-muted-foreground">
                  {savedDoctorsQuery.data?.length ?? 0}
                </span>
              </div>
              <Link
                to="/history"
                className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline"
              >
                Manage saved doctors
                <ArrowRight className="size-3" aria-hidden="true" />
              </Link>
            </div>
          </aside>
        ) : null}

        {/* Variant B 2-pane Grid */}
        <div className="grid flex-1 grid-cols-1 lg:grid-cols-12">
          {/* LEFT PANE: Conversation */}
          <section
            aria-label="Your Conversation"
            className="flex flex-col border-b border-border bg-background lg:col-span-5 lg:border-r lg:border-b-0"
          >
            <div className="flex items-center justify-between border-b border-border/70 px-5 py-3">
              <h2 className="text-xs font-semibold text-foreground">
                Your Conversation
              </h2>
              <span className="text-[11px] text-muted-foreground">
                Guided Specialist Discovery
              </span>
            </div>

            <div data-testid="chat-message-list" className="space-y-4 p-5">
              {isIdentityLoading ? (
                <div
                  role="status"
                  className="inline-flex items-center gap-2 rounded-xl border border-border bg-muted/40 px-4 py-3 text-xs text-muted-foreground"
                >
                  <Spinner className="size-3.5" />
                  <span>Checking your session…</span>
                </div>
              ) : hasIdentityError ? (
                <div
                  role="alert"
                  className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-xs text-foreground"
                >
                  <div className="font-semibold text-destructive">
                    We couldn&apos;t verify your session
                  </div>
                  <p className="mt-1.5 leading-relaxed text-muted-foreground">
                    We could not load your account details right now, so guided
                    specialist discovery is temporarily paused. Please try again
                    or sign out and sign back in.
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        void refreshIdentity()
                      }}
                    >
                      Try again
                    </Button>
                    {isClerkSignedIn ? (
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => {
                          void signOut()
                        }}
                      >
                        Sign out
                      </Button>
                    ) : null}
                  </div>
                </div>
              ) : needsConsentConfirmation ? (
                <div className="rounded-xl border border-primary/30 bg-primary/5 p-4 text-xs text-foreground">
                  <div className="flex items-center gap-2 font-semibold">
                    <ShieldCheck
                      className="size-4 text-primary"
                      aria-hidden="true"
                    />
                    Confirmation needed above
                  </div>
                  <p className="mt-1.5 leading-relaxed text-muted-foreground">
                    Please confirm the two notices at the top of the page before
                    describing your symptoms. MediBridge AI helps you find the
                    right type of doctor and check published hospital clinic
                    times—it does not diagnose conditions.
                  </p>
                </div>
              ) : messages.length === 0 ? (
                <div className="space-y-4">
                  <div className="rounded-xl border border-border bg-muted/40 p-4 text-sm leading-relaxed text-foreground">
                    <p className="font-medium">
                      Tell me what symptoms you are experiencing, how long they
                      have lasted, and your preferred district.
                    </p>
                    <p className="mt-1.5 text-xs text-muted-foreground">
                      I will organize your health summary, suggest relevant
                      medical specialties, and show doctors with published
                      private hospital schedules.
                    </p>
                  </div>

                  <div className="space-y-2">
                    <p className="text-[11px] font-medium text-muted-foreground">
                      Try an example
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {STARTER_PROMPTS.map((prompt) => (
                        <button
                          key={prompt}
                          type="button"
                          onClick={() => handleSendMessage(prompt)}
                          className="rounded-lg border border-border bg-card px-3 py-1.5 text-left text-xs text-foreground transition-colors hover:border-primary/50 hover:bg-primary/5"
                        >
                          {prompt}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                messages.map((msg) => (
                  <div key={msg.id} className="space-y-1">
                    <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                      <span className="font-medium text-foreground/80">
                        {msg.role === 'patient'
                          ? 'You'
                          : 'MediBridge Assistant'}
                      </span>
                    </div>
                    <div
                      className={`rounded-xl px-3.5 py-2.5 text-sm leading-relaxed ${
                        msg.role === 'patient'
                          ? 'bg-foreground text-background'
                          : 'border border-border bg-muted/40 text-foreground'
                      }`}
                    >
                      {msg.text}
                    </div>
                  </div>
                ))
              )}

              {clarificationTurnsUsed > 0 &&
              !specialties &&
              !isEmergencyActive &&
              !degraded ? (
                <div
                  role="status"
                  className="rounded-xl border border-primary/25 bg-primary/5 p-3 text-xs text-foreground"
                >
                  <p className="font-medium">
                    Quick follow-up (
                    {Math.min(clarificationTurnsUsed, MAX_CLARIFICATION_TURNS)}{' '}
                    of {MAX_CLARIFICATION_TURNS})
                  </p>
                  <p className="mt-0.5 text-muted-foreground">
                    Share a few more details about your main symptoms or how
                    long they have lasted so we can suggest the most relevant
                    specialties.
                  </p>
                </div>
              ) : null}

              {isClarifyingEmergency ? (
                <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-100">
                  Please describe what you are experiencing now (or remove the
                  mistaken symptom in your Health Summary) so we can re-check
                  safety.
                </div>
              ) : null}

              {statusNotice ? (
                <div
                  role="status"
                  className="inline-flex items-center gap-2 rounded-lg border border-border bg-muted/50 px-3 py-2 text-xs text-muted-foreground"
                >
                  <Spinner className="size-3.5" />
                  <span>{statusNotice.label}</span>
                </div>
              ) : null}

              {streamError ? (
                <div
                  role="alert"
                  className="rounded-xl border border-destructive/30 bg-destructive/5 px-3.5 py-2.5 text-xs text-destructive"
                >
                  {streamError}
                </div>
              ) : null}

              <div ref={chatEndRef} />
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault()
                handleSendMessage()
              }}
              className="border-t border-border bg-muted/40 p-3 lg:border-b"
            >
              <div className="flex gap-2">
                <input
                  type="text"
                  disabled={!hasConsented || isEmergencyActive || isStreaming}
                  value={draftMessage}
                  onChange={(e) => setDraftMessage(e.target.value)}
                  placeholder={
                    isIdentityLoading
                      ? 'Checking your session…'
                      : hasIdentityError
                        ? 'Verify your session to start…'
                        : !hasConsented
                          ? 'Confirm the notice above to start…'
                          : isEmergencyActive
                            ? 'Chat paused while urgent safety notice is shown'
                            : 'Describe your symptoms or ask a follow-up…'
                  }
                  aria-label="Describe your symptoms"
                  className="flex-1 rounded-lg border border-input bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                />
                <Button
                  type="submit"
                  disabled={
                    !hasConsented ||
                    isEmergencyActive ||
                    isStreaming ||
                    !draftMessage.trim()
                  }
                >
                  <Send className="mr-1.5 size-4" aria-hidden="true" />
                  Send
                </Button>
              </div>
              <p className="mt-2 text-[11px] text-muted-foreground">
                Not a medical diagnosis or prescription service. For
                emergencies, call 1990 immediately.
              </p>
            </form>
          </section>

          {/* RIGHT PINNED PANE: Health Summary, Specialty Navigation & Doctor Shortlist */}
          <section
            aria-label="Health Summary and Doctor Shortlist"
            className={`flex flex-col gap-5 overflow-y-auto p-5 lg:col-span-7 ${
              !hasConsented ? 'pointer-events-none opacity-50' : ''
            }`}
          >
            <GuestTransferBanner />

            {safety?.outcome === 'emergency' && !isClarifyingEmergency ? (
              <EmergencyTakeover
                safety={safety}
                onClarifyNonEmergency={() => setIsClarifyingEmergency(true)}
              />
            ) : (
              <>
                {safety?.outcome === 'urgent_same_day' &&
                safety.escalation_copy ? (
                  <div
                    role="alert"
                    className="flex items-start gap-2.5 rounded-xl border border-amber-400 bg-amber-50 px-4 py-3 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100"
                  >
                    <AlertTriangle
                      className="mt-0.5 size-4 shrink-0 text-amber-700 dark:text-amber-300"
                      aria-hidden="true"
                    />
                    <div>
                      <p className="font-semibold">
                        Same-day medical attention recommended
                      </p>
                      <p className="mt-0.5 leading-relaxed">
                        {safety.escalation_copy}
                      </p>
                    </div>
                  </div>
                ) : null}

                {safety?.watermark_unreviewed && safety.unreviewed_notice ? (
                  <div className="rounded-lg border border-border bg-muted/60 px-3.5 py-2 text-[11px] text-muted-foreground">
                    {safety.unreviewed_notice}
                  </div>
                ) : null}

                {/* Degraded Mode Fallback Banner */}
                {degraded ? (
                  <div
                    role="alert"
                    data-testid="degraded-banner"
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100"
                  >
                    <div className="space-y-0.5">
                      <p className="font-semibold">
                        Guided chat is temporarily unavailable
                      </p>
                      <p className="leading-relaxed text-amber-900 dark:text-amber-200">
                        {degraded.message}
                      </p>
                    </div>
                    {degraded.manual_search_available ? (
                      <Button asChild size="sm" variant="default">
                        <Link to="/directory" search={degradedDirectorySearch}>
                          <Search
                            className="mr-1.5 size-3.5"
                            aria-hidden="true"
                          />
                          Search Doctor Directory
                        </Link>
                      </Button>
                    ) : null}
                  </div>
                ) : null}

                {/* Pinned Editable Structured Intake Card */}
                <div className="lg:sticky lg:top-0 lg:z-10">
                  <HealthSummaryCard
                    intake={intake}
                    disabled={!hasConsented || isStreaming}
                    isUpdating={isUpdatingIntake}
                    canSubmitEdit={hasTurns}
                    onSubmitPatch={handleSubmitIntakePatch}
                  />
                </div>

                {/* Specialty Navigation Chips */}
                {specialties && specialties.items.length > 0 ? (
                  <div className="space-y-2">
                    <div
                      role="group"
                      aria-label="Suggested specialties"
                      className="flex flex-wrap items-center gap-2"
                    >
                      <button
                        type="button"
                        onClick={() => setSelectedSpecialtyCode(null)}
                        className={`rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                          selectedSpecialtyCode === null
                            ? 'bg-foreground text-background'
                            : 'border border-border bg-card text-foreground hover:border-primary/50'
                        }`}
                      >
                        All suggested specialties ({allDoctors.length})
                      </button>

                      {specialties.items.map((spec) => {
                        const isSelected =
                          selectedSpecialtyCode === spec.specialty_code
                        const label = spec.is_fallback
                          ? `${spec.display_name} (Safe first stop)`
                          : spec.display_name

                        return (
                          <button
                            key={spec.specialty_code}
                            type="button"
                            onClick={() =>
                              setSelectedSpecialtyCode(
                                isSelected ? null : spec.specialty_code,
                              )
                            }
                            className={`rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                              isSelected
                                ? 'bg-primary text-primary-foreground'
                                : 'border border-border bg-card text-foreground hover:border-primary/50'
                            }`}
                          >
                            {label}
                          </button>
                        )
                      })}
                    </div>

                    <p className="text-[11px] text-muted-foreground">
                      {specialties.uncertainty_note}
                    </p>
                  </div>
                ) : null}

                {/* Doctor Shortlist Grid */}
                {shortlist ? (
                  visibleDoctors.length > 0 ? (
                    <div className="grid gap-3 md:grid-cols-2">
                      {visibleDoctors.map((doc) => (
                        <ShortlistCard
                          key={doc.doctor_id}
                          doctor={doc}
                          canSave={canAccessSavedHistory}
                          isSaved={savedDoctorIds.has(doc.doctor_id)}
                          isSaving={toggleSaveMutation.isPending}
                          onToggleSave={(doctorId, currentlySaved) =>
                            toggleSaveMutation.mutate({
                              doctorId,
                              currentlySaved,
                            })
                          }
                          onOpenRedirect={setRedirectTarget}
                        />
                      ))}
                    </div>
                  ) : (
                    <div className="rounded-xl border border-dashed border-border bg-card p-6 text-center text-xs text-muted-foreground">
                      <p className="font-medium text-foreground">
                        No doctors matched all of your current filters
                      </p>
                      <p className="mt-1">
                        Try selecting &ldquo;All suggested specialties&rdquo;,
                        changing your district above, or browsing the full
                        directory.
                      </p>
                      <Button
                        asChild
                        variant="outline"
                        size="sm"
                        className="mt-3"
                      >
                        <Link to="/directory" search={degradedDirectorySearch}>
                          Browse Doctor &amp; Hospital Directory
                        </Link>
                      </Button>
                    </div>
                  )
                ) : !degraded ? (
                  <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card/60 p-8 text-center">
                    <span className="flex size-10 items-center justify-center rounded-xl bg-primary/10 text-primary">
                      <Sparkles className="size-5" aria-hidden="true" />
                    </span>
                    <h3 className="mt-3 text-sm font-semibold text-foreground">
                      Your suggested specialties and doctors will appear here
                    </h3>
                    <p className="mt-1 max-w-md text-xs leading-relaxed text-muted-foreground">
                      Start by describing your health concern on the left. You
                      can also browse doctors and published hospital schedules
                      directly in the{' '}
                      <Link
                        to="/directory"
                        className="font-medium text-primary hover:underline"
                      >
                        Doctor &amp; Hospital Directory
                      </Link>
                      .
                    </p>
                  </div>
                ) : null}
              </>
            )}
          </section>
        </div>
      </div>

      <ExternalRedirectModal
        target={redirectTarget}
        onClose={() => setRedirectTarget(null)}
      />
    </main>
  )
}
