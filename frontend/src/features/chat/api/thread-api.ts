import { env } from '@/env'
import type { StoredMessage, Thread } from '@/features/chat/types'

const API_BASE = env.VITE_API_URL ?? 'http://localhost:8000'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...init?.headers,
    },
  })

  if (!response.ok) {
    const detail = await response.text()
    throw new Error(detail || `Request failed (${response.status})`)
  }

  return response.json() as Promise<T>
}

export async function listThreads(userId: string) {
  return request<Thread[]>(`/api/v1/users/${userId}/threads`)
}

export async function createThread(userId: string) {
  return request<Thread>(`/api/v1/users/${userId}/threads`, { method: 'POST' })
}

export async function listMessages(userId: string, threadId: string) {
  return request<StoredMessage[]>(
    `/api/v1/users/${userId}/threads/${threadId}/messages`,
  )
}
