import { createFileRoute } from '@tanstack/react-router'

import { DiscoveryWorkspace } from '@/features/discovery/discovery-workspace'

export interface HomeSearchParams {
  threadId?: string
}

export const Route = createFileRoute('/')({
  validateSearch: (search: Record<string, unknown>): HomeSearchParams => ({
    threadId:
      typeof search.threadId === 'string' && search.threadId.trim()
        ? search.threadId.trim()
        : undefined,
  }),
  component: HomePage,
})

export function HomePage() {
  const { threadId } = Route.useSearch()
  return <DiscoveryWorkspace initialThreadId={threadId} />
}
