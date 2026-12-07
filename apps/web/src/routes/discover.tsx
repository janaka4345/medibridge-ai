import { createFileRoute } from '@tanstack/react-router'

import { DiscoveryWorkspace } from '@/features/discovery/discovery-workspace'

export interface DiscoverSearchParams {
  threadId?: string
}

export const Route = createFileRoute('/discover')({
  validateSearch: (search: Record<string, unknown>): DiscoverSearchParams => ({
    threadId:
      typeof search.threadId === 'string' && search.threadId.trim()
        ? search.threadId.trim()
        : undefined,
  }),
  component: DiscoverPage,
})

export function DiscoverPage() {
  const { threadId } = Route.useSearch()
  return <DiscoveryWorkspace initialThreadId={threadId} />
}
