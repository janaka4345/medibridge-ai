import type { DataSourceItem, StagedChangeItem } from '../mock-data'

export interface AdminReviewVariantProps {
  sources: DataSourceItem[]
  changes: StagedChangeItem[]
  selectedChangeId: string
  lastActionNotice: string | null
  onSelectChange: (id: string) => void
  onTriggerCrawl: (sourceId: string) => void
  onApprove: (changeId: string) => void
  onReject: (changeId: string, reason: string) => void
  onMergeDuplicate: (changeId: string) => void
  onResetQueue: () => void
}
