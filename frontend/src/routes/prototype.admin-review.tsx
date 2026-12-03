/**
 * THROWAWAY UI PROTOTYPE — Ticket: Prototype Patient Doctor Discovery chat flow and Admin review queue UX
 * Three structurally different variants of the Catalog Administrator review queue,
 * switchable via ?variant=A|B|C and the floating bottom bar.
 */
import { useState } from 'react'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import {
  PrototypeSwitcher,
  type VariantKey,
  type VariantOption,
} from '@/components/prototype/PrototypeSwitcher'
import {
  INITIAL_DATA_SOURCES,
  INITIAL_STAGED_CHANGES,
  type DataSourceItem,
  type StagedChangeItem,
} from '@/components/prototype/mock-data'
import { AdminReviewVariantA } from '@/components/prototype/admin/VariantA'
import { AdminReviewVariantB } from '@/components/prototype/admin/VariantB'
import { AdminReviewVariantC } from '@/components/prototype/admin/VariantC'

const VARIANTS: VariantOption[] = [
  { key: 'A', name: 'Split Inbox + Field Diff' },
  { key: 'B', name: 'Tabbed + Focus Doctor Card (B+C)' },
  { key: 'C', name: 'Keyboard Focus Workstation' },
]

function normalizeVariant(raw: unknown): VariantKey {
  if (raw === 'A' || raw === 'B' || raw === 'C') return raw
  return 'A'
}

export const Route = createFileRoute('/prototype/admin-review')({
  validateSearch: (search: Record<string, unknown>) => ({
    variant: normalizeVariant(search.variant),
  }),
  component: AdminReviewPrototypePage,
})

function AdminReviewPrototypePage() {
  const { variant } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })

  const [sources, setSources] = useState<DataSourceItem[]>(INITIAL_DATA_SOURCES)
  const [changes, setChanges] = useState<StagedChangeItem[]>(INITIAL_STAGED_CHANGES)
  const [selectedChangeId, setSelectedChangeId] = useState<string>(
    INITIAL_STAGED_CHANGES[0].id,
  )
  const [lastActionNotice, setLastActionNotice] = useState<string | null>(null)

  const handleTriggerCrawl = (sourceId: string) => {
    const src = sources.find((s) => s.id === sourceId)
    if (!src || src.legalClearance !== 'approved') return

    setSources((prev) =>
      prev.map((s) =>
        s.id === sourceId ? { ...s, lastStatus: 'running' } : s,
      ),
    )
    setLastActionNotice(`Checking ${src.name} for schedule updates…`)

    window.setTimeout(() => {
      const newId = `SC-${1046 + Math.floor(Math.random() * 50)}`
      setSources((prev) =>
        prev.map((s) =>
          s.id === sourceId
            ? {
                ...s,
                lastStatus: 'completed',
                lastCrawlAt: 'Just now',
                itemsStaged: s.itemsStaged + 1,
              }
            : s,
        ),
      )
      setChanges((prev) => [
        {
          id: newId,
          changeType: 'schedule_update',
          status: 'pending',
          doctorName: 'Dr. Rohan Wijesekera',
          specialty: 'Cardiology',
          sourceName: src.name,
          sourceUrl: `https://${src.domain}/consultants/rohan-wijesekera`,
          observedAt: 'Just now',
          slmcNumber: 'SLMC-19304',
          summary: `New Friday evening clinic session found on ${src.name}.`,
          diffs: [
            {
              field: 'SLMC Registration',
              currentValue: 'SLMC-19304 (Verified Specialist)',
              incomingValue: 'SLMC-19304',
              changed: false,
            },
            {
              field: 'Friday Session',
              currentValue: null,
              incomingValue: '18:00 – 20:00',
              changed: true,
            },
          ],
        },
        ...prev,
      ])
      setSelectedChangeId(newId)
      setLastActionNotice(
        `Finished checking ${src.name}: 1 new doctor update added for review (11 unchanged listings skipped automatically).`,
      )
    }, 900)
  }

  const handleApprove = (changeId: string) => {
    const target = changes.find((c) => c.id === changeId)
    setChanges((prev) =>
      prev.map((c) => (c.id === changeId ? { ...c, status: 'approved' } : c)),
    )
    setLastActionNotice(
      `Published update for ${target?.doctorName ?? 'doctor'} to the public directory.`,
    )
  }

  const handleReject = (changeId: string, reason: string) => {
    const target = changes.find((c) => c.id === changeId)
    setChanges((prev) =>
      prev.map((c) =>
        c.id === changeId
          ? { ...c, status: 'rejected', decisionNote: reason }
          : c,
      ),
    )
    setLastActionNotice(
      `Declined update for ${target?.doctorName ?? 'doctor'}. The public directory was not changed.`,
    )
  }

  const handleMergeDuplicate = (changeId: string) => {
    const target = changes.find((c) => c.id === changeId)
    setChanges((prev) =>
      prev.map((c) => (c.id === changeId ? { ...c, status: 'merged' } : c)),
    )
    setLastActionNotice(
      `Combined with ${target?.duplicateCandidate?.fullName ?? 'existing doctor'}'s verified profile and added the new hospital schedule.`,
    )
  }

  const handleResetQueue = () => {
    setSources(INITIAL_DATA_SOURCES)
    setChanges(INITIAL_STAGED_CHANGES)
    setSelectedChangeId(INITIAL_STAGED_CHANGES[0].id)
    setLastActionNotice('Sample review list restored.')
  }

  const sharedProps = {
    sources,
    changes,
    selectedChangeId,
    lastActionNotice,
    onSelectChange: setSelectedChangeId,
    onTriggerCrawl: handleTriggerCrawl,
    onApprove: handleApprove,
    onReject: handleReject,
    onMergeDuplicate: handleMergeDuplicate,
    onResetQueue: handleResetQueue,
  }

  return (
    <div className="relative">
      {variant === 'A' && <AdminReviewVariantA {...sharedProps} />}
      {variant === 'B' && <AdminReviewVariantB {...sharedProps} />}
      {variant === 'C' && <AdminReviewVariantC {...sharedProps} />}

      <PrototypeSwitcher
        surface="admin-review"
        variants={VARIANTS}
        current={variant}
        onSelect={(next) =>
          navigate({
            search: { variant: next },
            replace: true,
          })
        }
      />
    </div>
  )
}
