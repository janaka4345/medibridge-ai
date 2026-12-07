import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

import { AdminIngestionWorkbench } from './admin-ingestion-workbench'
import type { CrawlRun, DataSource, StagedChange } from './types'
import { TooltipProvider } from '@/components/ui/tooltip'
import type { Specialty } from '@/features/directory/types'

beforeAll(() => {
  if (typeof globalThis.ResizeObserver === 'undefined') {
    globalThis.ResizeObserver = class ResizeObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  }
})

const FORBIDDEN_JARGON =
  /\b(crawler_writer|pg_trgm|JSON|SQL|TTL|LLM|PII|CRUD|unverified_sourced|catalog_revisions|celery|app_user)\b/i

const SPECIALTIES: Specialty[] = [
  {
    id: 'spec-1',
    code: 'cardiology',
    nameI18n: { en: 'Cardiology' },
    isActive: true,
  },
  {
    id: 'spec-2',
    code: 'pediatrics',
    nameI18n: { en: 'Pediatrics' },
    isActive: true,
  },
  {
    id: 'spec-3',
    code: 'general_medicine',
    nameI18n: { en: 'General Medicine' },
    isActive: true,
  },
]

const DATA_SOURCES: DataSource[] = [
  {
    id: 'src-durdans',
    code: 'durdans',
    name: 'Durdans Hospital Resident Consultants',
    spiderName: 'durdans',
    entityType: 'doctor_profile',
    baseUrl: 'https://www.durdans.com/our-resident-consultants/',
    legalClearanceStatus: 'approved',
    legalClearanceNotes: 'First-party static directory.',
    isEnabled: true,
    robotsObey: false,
    crawlDelaySec: 2.5,
    crawlMode: 'fixture',
    crawlConfig: {},
    createdAt: '2026-12-01T08:00:00Z',
    updatedAt: '2026-12-01T08:00:00Z',
  },
  {
    id: 'src-nawaloka',
    code: 'nawaloka',
    name: 'Nawaloka Hospitals Network',
    spiderName: 'nawaloka',
    entityType: 'hospital_branch',
    baseUrl: 'https://www.nawaloka.com/',
    legalClearanceStatus: 'pending_review',
    legalClearanceNotes: 'Pending manual permission review.',
    isEnabled: false,
    robotsObey: false,
    crawlDelaySec: 2.5,
    crawlMode: 'fixture',
    crawlConfig: {},
    createdAt: '2026-12-01T08:00:00Z',
    updatedAt: '2026-12-01T08:00:00Z',
  },
]

const CRAWL_RUNS: CrawlRun[] = [
  {
    id: 'run-1',
    sourceId: 'src-durdans',
    status: 'completed',
    crawlMode: 'fixture',
    triggeredByUserId: 'admin-1',
    celeryTaskId: 'task-1',
    itemsScraped: 6,
    itemsInvalid: 0,
    itemsSkippedNonDoctor: 1,
    itemsSuppressedOptOut: 0,
    itemsUnchangedHeartbeat: 3,
    stagedChangesCreated: 3,
    errorSummary: null,
    telemetry: { items_scraped: 6 },
    startedAt: '2026-12-07T03:00:00Z',
    finishedAt: '2026-12-07T03:00:12Z',
    createdAt: '2026-12-07T03:00:00Z',
    updatedAt: '2026-12-07T03:00:12Z',
  },
  {
    id: 'run-drift',
    sourceId: 'src-durdans',
    status: 'drift_aborted',
    crawlMode: 'live',
    triggeredByUserId: 'admin-1',
    celeryTaskId: 'task-2',
    itemsScraped: 0,
    itemsInvalid: 0,
    itemsSkippedNonDoctor: 0,
    itemsSuppressedOptOut: 0,
    itemsUnchangedHeartbeat: 0,
    stagedChangesCreated: 0,
    errorSummary: 'Page structure dropped below expected consultant count.',
    telemetry: { drift_detected: true },
    startedAt: '2026-12-06T03:00:00Z',
    finishedAt: '2026-12-06T03:00:05Z',
    createdAt: '2026-12-06T03:00:00Z',
    updatedAt: '2026-12-06T03:00:05Z',
  },
]

const STAGED_CHANGES: StagedChange[] = [
  {
    id: 'chg-update',
    crawlRunId: 'run-1',
    stagedItemId: 'item-1',
    sourceId: 'src-durdans',
    entityType: 'doctor_profile',
    externalSourceKey: 'durdans:dr-ruwan-jayawardena',
    changeType: 'update',
    matchedEntityId: 'doc-ruwan',
    matchMethod: 'slmc_number',
    duplicateCandidateIds: [],
    duplicateCandidates: [],
    proposedPayload: {
      canonical_name: 'Dr. Ruwan Jayawardena',
      title: 'Senior Consultant Cardiologist',
      qualifications_raw: 'MBBS, MD, MRCP (UK)',
      hospital_name: 'Durdans Hospital',
      branch_name: 'Colombo 03',
      source_url: 'https://www.durdans.com/doctors/dr-ruwan-jayawardena/',
      booking_url: 'https://www.durdans.com/appointments/',
      slmc_number: 'SLMC-40219',
      published_schedules: [
        {
          day: 'Monday',
          time: '4:00 PM – 6:30 PM',
          hospital: 'Durdans Hospital',
        },
      ],
    },
    diffFields: {
      affiliations: {
        before: 'Asiri Central Hospital',
        after: 'Durdans Hospital (Colombo 03)',
      },
      published_schedules: {
        before: 'Monday 3:00 PM – 5:00 PM',
        after: 'Monday 4:00 PM – 6:30 PM',
      },
    },
    resolvedSpecialtyCodes: ['cardiology'],
    unmappedSpecialtyLabels: [],
    reviewStatus: 'pending',
    reviewedByUserId: null,
    reviewedAt: null,
    reviewReason: null,
    appliedEntityId: null,
    createdAt: '2026-12-07T03:00:10Z',
    updatedAt: '2026-12-07T03:00:10Z',
  },
  {
    id: 'chg-duplicate',
    crawlRunId: 'run-1',
    stagedItemId: 'item-2',
    sourceId: 'src-durdans',
    entityType: 'doctor_profile',
    externalSourceKey: 'durdans:dr-r-jayawardena',
    changeType: 'duplicate_candidate',
    matchedEntityId: null,
    matchMethod: 'pg_trgm',
    duplicateCandidateIds: ['doc-ruwan'],
    duplicateCandidates: [
      {
        doctorId: 'doc-ruwan',
        canonicalName: 'Dr. Ruwan Jayawardena',
        similarity: 0.88,
      },
    ],
    proposedPayload: {
      canonical_name: 'Dr. R. Jayawardena',
      qualifications_raw: 'MBBS (Peradeniya), MD (Paediatrics)',
      hospital_name: 'Durdans Hospital',
      source_url: 'https://www.durdans.com/our-resident-consultants/',
      slmc_number: null,
    },
    diffFields: {},
    resolvedSpecialtyCodes: ['pediatrics'],
    unmappedSpecialtyLabels: [],
    reviewStatus: 'pending',
    reviewedByUserId: null,
    reviewedAt: null,
    reviewReason: null,
    appliedEntityId: null,
    createdAt: '2026-12-07T03:00:11Z',
    updatedAt: '2026-12-07T03:00:11Z',
  },
  {
    id: 'chg-unmapped',
    crawlRunId: 'run-1',
    stagedItemId: 'item-3',
    sourceId: 'src-durdans',
    entityType: 'doctor_profile',
    externalSourceKey: 'durdans:dr-t-wickramasinghe',
    changeType: 'new',
    matchedEntityId: null,
    matchMethod: null,
    duplicateCandidateIds: [],
    duplicateCandidates: [],
    proposedPayload: {
      canonical_name: 'Dr. T. Wickramasinghe',
      qualifications_raw: 'MBBS, MD, FACC',
      hospital_name: 'Durdans Hospital',
      source_url: 'https://www.durdans.com/doctors/dr-t-wickramasinghe/',
      slmc_number: null,
    },
    diffFields: {},
    resolvedSpecialtyCodes: [],
    unmappedSpecialtyLabels: ['Interventional Electrophysiology'],
    reviewStatus: 'pending',
    reviewedByUserId: null,
    reviewedAt: null,
    reviewReason: null,
    appliedEntityId: null,
    createdAt: '2026-12-07T03:00:12Z',
    updatedAt: '2026-12-07T03:00:12Z',
  },
]

function mockFetchHandlers(overrides?: {
  onApprove?: (id: string, body: Record<string, unknown>) => void
  onMerge?: (id: string, body: Record<string, unknown>) => void
  onReject?: (id: string, body: Record<string, unknown>) => void
  onTrigger?: (sourceId: string, body: Record<string, unknown>) => void
}) {
  let stagedChanges = structuredClone(STAGED_CHANGES)
  const crawlRuns = structuredClone(CRAWL_RUNS)

  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = typeof input === 'string' ? input : input.toString()
    const method = init?.method ?? 'GET'
    const body = init?.body
      ? (JSON.parse(String(init.body)) as Record<string, unknown>)
      : {}

    if (url.includes('/api/catalog/specialties')) {
      return new Response(JSON.stringify(SPECIALTIES), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }

    if (url.includes('/api/ingestion/admin/data-sources') && method === 'GET') {
      return new Response(JSON.stringify(DATA_SOURCES), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }

    if (url.includes('/crawl-runs') && method === 'POST') {
      const match = url.match(/data-sources\/([^/]+)\/crawl-runs/)
      const sourceId = match?.[1] ?? 'src-durdans'
      overrides?.onTrigger?.(sourceId, body)
      const createdRun: CrawlRun = {
        ...CRAWL_RUNS[0],
        id: 'run-new',
        sourceId,
        status: 'completed',
      }
      crawlRuns.unshift(createdRun)
      return new Response(JSON.stringify(createdRun), {
        status: 201,
        headers: { 'Content-Type': 'application/json' },
      })
    }

    if (url.includes('/api/ingestion/admin/crawl-runs') && method === 'GET') {
      return new Response(JSON.stringify(crawlRuns), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }

    if (
      url.includes('/api/ingestion/admin/staged-changes') &&
      method === 'GET'
    ) {
      return new Response(JSON.stringify(stagedChanges), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }

    if (url.includes('/approve') && method === 'POST') {
      const match = url.match(/staged-changes\/([^/]+)\/approve/)
      const id = match?.[1] ?? ''
      overrides?.onApprove?.(id, body)
      stagedChanges = stagedChanges.map((c) =>
        c.id === id ? { ...c, reviewStatus: 'approved' } : c,
      )
      const updated = stagedChanges.find((c) => c.id === id)
      return new Response(JSON.stringify(updated), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }

    if (url.includes('/merge') && method === 'POST') {
      const match = url.match(/staged-changes\/([^/]+)\/merge/)
      const id = match?.[1] ?? ''
      overrides?.onMerge?.(id, body)
      stagedChanges = stagedChanges.map((c) =>
        c.id === id ? { ...c, reviewStatus: 'merged' } : c,
      )
      const updated = stagedChanges.find((c) => c.id === id)
      return new Response(JSON.stringify(updated), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }

    if (url.includes('/reject') && method === 'POST') {
      const match = url.match(/staged-changes\/([^/]+)\/reject/)
      const id = match?.[1] ?? ''
      overrides?.onReject?.(id, body)
      stagedChanges = stagedChanges.map((c) =>
        c.id === id ? { ...c, reviewStatus: 'rejected' } : c,
      )
      const updated = stagedChanges.find((c) => c.id === id)
      return new Response(JSON.stringify(updated), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    }

    return new Response(JSON.stringify({ detail: 'Not found' }), {
      status: 404,
      headers: { 'Content-Type': 'application/json' },
    })
  })
}

function renderWorkbench() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <TooltipProvider delayDuration={0}>
        <AdminIngestionWorkbench />
      </TooltipProvider>
    </QueryClientProvider>,
  )
}

describe('AdminIngestionWorkbench', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('renders diff highlighting for changed affiliations and schedules, clean Source Details, and 3-column action tooltips with zero engineering jargon', async () => {
    mockFetchHandlers()
    const { container } = renderWorkbench()

    // First staged change is expanded by default
    await waitFor(() => {
      expect(screen.getByText('Asiri Central Hospital')).toBeTruthy()
    })

    // Diff highlighting: red strikethrough current -> bold emerald incoming
    const oldAffiliation = screen.getByText('Asiri Central Hospital')
    expect(oldAffiliation.className).toContain('line-through')
    const newAffiliation = screen.getByText('Durdans Hospital (Colombo 03)')
    expect(newAffiliation.className).toContain('text-emerald-800')

    const oldSchedule = screen.getByText('Monday 3:00 PM – 5:00 PM')
    expect(oldSchedule.className).toContain('line-through')
    const newSchedule = screen.getByText('Monday 4:00 PM – 6:30 PM')
    expect(newSchedule.className).toContain('text-emerald-800')

    // Clean Source Details panel (no DB writer role or engineering jargon)
    const sourceDetails = screen.getByText('Source Details').closest('aside')
    expect(sourceDetails).not.toBeNull()
    expect(
      within(sourceDetails as HTMLElement).getByText('SLMC-40219'),
    ).toBeTruthy()
    expect(
      within(sourceDetails as HTMLElement).getByRole('link', {
        name: /view hospital webpage/i,
      }),
    ).toBeTruthy()

    // 3-column action bar: Reject, Merge (disabled when no duplicate), Approve & Publish
    const rejectBtn = screen.getByRole('button', { name: /^reject$/i })
    const mergeBtn = screen.getByRole('button', { name: /merge duplicate/i })
    const approveBtn = screen.getByRole('button', {
      name: /approve & publish/i,
    })

    expect((rejectBtn as HTMLButtonElement).disabled).toBe(false)
    expect((mergeBtn as HTMLButtonElement).disabled).toBe(true)
    expect((approveBtn as HTMLButtonElement).disabled).toBe(false)

    // Hover/focus on Reject, Merge (disabled), and Approve buttons reveal light-card plain-English tooltips
    fireEvent.focus(rejectBtn)
    await waitFor(() => {
      expect(
        screen.getAllByText(/decline this update/i).length,
      ).toBeGreaterThan(0)
    })
    fireEvent.blur(rejectBtn)

    // Disabled Merge button's wrapper trigger shows why Merge is unavailable
    const mergeTrigger = mergeBtn.parentElement as HTMLElement
    fireEvent.pointerMove(mergeTrigger)
    await waitFor(() => {
      expect(
        screen.getAllByText(/combine duplicate \(not available\)/i).length,
      ).toBeGreaterThan(0)
    })

    fireEvent.focus(approveBtn)
    await waitFor(() => {
      expect(
        screen.getAllByText(/publish to doctor directory/i).length,
      ).toBeGreaterThan(0)
    })

    // Zero engineering jargon anywhere in rendered page
    expect(container.textContent).not.toMatch(FORBIDDEN_JARGON)
  })

  it('allows rejecting a staged change with plain-English review note', async () => {
    const rejectCalls: Array<{ id: string; body: Record<string, unknown> }> = []
    mockFetchHandlers({
      onReject: (id, body) => rejectCalls.push({ id, body }),
    })

    renderWorkbench()

    await waitFor(() => {
      expect(screen.getByLabelText(/review note/i)).toBeTruthy()
    })

    fireEvent.change(screen.getByLabelText(/review note/i), {
      target: { value: 'Schedule hours already superseded by hospital' },
    })
    fireEvent.click(screen.getByRole('button', { name: /^reject$/i }))

    await waitFor(() => {
      expect(rejectCalls.length).toBe(1)
    })
    expect(rejectCalls[0].id).toBe('chg-update')
    expect(rejectCalls[0].body.reason).toBe(
      'Schedule hours already superseded by hospital',
    )
  })

  it('maps an unmapped specialty inline and sends newSpecialtyAliases when approving', async () => {
    const approvedCalls: Array<{ id: string; body: Record<string, unknown> }> =
      []
    mockFetchHandlers({
      onApprove: (id, body) => approvedCalls.push({ id, body }),
    })

    renderWorkbench()

    await waitFor(() => {
      expect(screen.getByText('Dr. T. Wickramasinghe')).toBeTruthy()
    })

    // Filter to unmapped specialties — first matching row auto-expands
    fireEvent.click(
      screen.getByRole('button', { name: /^needs specialty match \(1\)$/i }),
    )

    await waitFor(() => {
      expect(
        screen.getByLabelText(
          /match specialty for interventional electrophysiology/i,
        ),
      ).toBeTruthy()
    })

    // Approve button should be disabled until unmapped specialty is mapped when no resolved specialties exist
    const approveBtn = screen.getByRole('button', {
      name: /approve & publish/i,
    })
    expect((approveBtn as HTMLButtonElement).disabled).toBe(true)

    // Map "Interventional Electrophysiology" -> Cardiology
    fireEvent.change(
      screen.getByLabelText(
        /match specialty for interventional electrophysiology/i,
      ),
      { target: { value: 'cardiology' } },
    )

    expect((approveBtn as HTMLButtonElement).disabled).toBe(false)
    fireEvent.click(approveBtn)

    await waitFor(() => {
      expect(approvedCalls.length).toBe(1)
    })
    expect(approvedCalls[0].id).toBe('chg-unmapped')
    expect(approvedCalls[0].body.newSpecialtyAliases).toEqual([
      {
        alias: 'Interventional Electrophysiology',
        specialtyCode: 'cardiology',
      },
    ])
  })

  it('supports merging a possible duplicate and filtering tabs for Hospital Websites and Check History', async () => {
    const mergeCalls: Array<{ id: string; body: Record<string, unknown> }> = []
    const triggerCalls: Array<{
      sourceId: string
      body: Record<string, unknown>
    }> = []
    mockFetchHandlers({
      onMerge: (id, body) => mergeCalls.push({ id, body }),
      onTrigger: (sourceId, body) => triggerCalls.push({ sourceId, body }),
    })

    const { container } = renderWorkbench()

    await waitFor(() => {
      expect(screen.getByText('Dr. R. Jayawardena')).toBeTruthy()
    })

    // Filter to Possible duplicates — first matching row auto-expands
    fireEvent.click(
      screen.getByRole('button', { name: /possible duplicates/i }),
    )

    await waitFor(() => {
      expect(
        screen.getByText(/possible duplicate of dr\. ruwan jayawardena/i),
      ).toBeTruthy()
    })

    const mergeBtn = screen.getByRole('button', {
      name: /merge with dr\. ruwan jayawardena/i,
    })
    expect((mergeBtn as HTMLButtonElement).disabled).toBe(false)
    fireEvent.click(mergeBtn)

    await waitFor(() => {
      expect(mergeCalls.length).toBe(1)
    })
    expect(mergeCalls[0].id).toBe('chg-duplicate')
    expect(mergeCalls[0].body.targetDoctorId).toBe('doc-ruwan')

    // Switch to Hospital Websites tab
    fireEvent.click(screen.getByRole('tab', { name: /hospital websites/i }))
    await waitFor(() => {
      expect(
        screen.getByText('Durdans Hospital Resident Consultants'),
      ).toBeTruthy()
    })
    expect(screen.getByText('Nawaloka Hospitals Network')).toBeTruthy()
    expect(
      screen.getByText(/waiting for hospital permission before checking/i),
    ).toBeTruthy()

    // Trigger check for approved source
    const durdansCard = screen
      .getByText('Durdans Hospital Resident Consultants')
      .closest('article')
    expect(durdansCard).not.toBeNull()
    fireEvent.click(
      within(durdansCard as HTMLElement).getByRole('button', {
        name: /check website for updates/i,
      }),
    )
    await waitFor(() => {
      expect(triggerCalls.length).toBe(1)
    })
    expect(triggerCalls[0].sourceId).toBe('src-durdans')

    // Switch to Check History tab and verify telemetry & plain-English drift alert
    fireEvent.click(screen.getByRole('tab', { name: /check history/i }))
    await waitFor(() => {
      expect(screen.getByText(/website layout changed/i)).toBeTruthy()
    })
    expect(
      screen.getByText(
        /automatic updates were paused to protect the public directory/i,
      ),
    ).toBeTruthy()

    // Still zero engineering jargon
    expect(container.textContent).not.toMatch(FORBIDDEN_JARGON)
  })
})
