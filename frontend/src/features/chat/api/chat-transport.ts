import { DefaultChatTransport } from 'ai'

import { env } from '@/env'

const API_BASE = env.VITE_API_URL ?? 'http://localhost:8000'

export function createChatTransport(userId: string, threadId: string) {
  return new DefaultChatTransport({
    api: `${API_BASE}/api/v1/users/${userId}/threads/${threadId}/chat`,
  })
}
