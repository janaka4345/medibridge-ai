import { consumeDiscoveryStream } from './sse'
import type { DiscoveryStreamHandlers } from './sse'
import {
  guestTransferResponseSchema,
  savedDoctorItemSchema,
  savedDoctorListResponseSchema,
  threadDetailResponseSchema,
  threadListResponseSchema,
} from './types'
import type {
  GuestTransferResponse,
  IntakeEditPatch,
  SavedDoctorItem,
  ThreadDetailResponse,
  ThreadSummary,
} from './types'
import { ApiError, apiFetch, apiJson } from '@/lib/api-client'

async function extractStreamError(response: Response): Promise<ApiError> {
  const fallback = `Unable to reach the assistant right now (status ${response.status}).`
  try {
    const body: unknown = await response.json()
    if (
      typeof body === 'object' &&
      body !== null &&
      'detail' in body &&
      typeof body.detail === 'string' &&
      body.detail.trim().length > 0
    ) {
      return new ApiError(response.status, body.detail)
    }
    return new ApiError(response.status, fallback)
  } catch {
    return new ApiError(response.status, fallback)
  }
}

export async function sendDiscoveryMessageStream(
  threadId: string,
  message: string,
  handlers: DiscoveryStreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await apiFetch(
    `/api/discovery/threads/${threadId}/messages`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'text/event-stream',
      },
      body: JSON.stringify({ message }),
      signal,
    },
  )
  if (!response.ok) {
    throw await extractStreamError(response)
  }
  await consumeDiscoveryStream(response, handlers)
}

export async function patchDiscoveryIntakeStream(
  threadId: string,
  patch: IntakeEditPatch,
  handlers: DiscoveryStreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await apiFetch(`/api/discovery/threads/${threadId}/intake`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    },
    body: JSON.stringify(patch),
    signal,
  })
  if (!response.ok) {
    throw await extractStreamError(response)
  }
  await consumeDiscoveryStream(response, handlers)
}

export async function fetchDiscoveryThreads(): Promise<Array<ThreadSummary>> {
  const data = await apiJson<unknown>('/api/discovery/threads')
  return threadListResponseSchema.parse(data).items
}

export async function fetchDiscoveryThreadDetail(
  threadId: string,
): Promise<ThreadDetailResponse> {
  const data = await apiJson<unknown>(`/api/discovery/threads/${threadId}`)
  return threadDetailResponseSchema.parse(data)
}

export async function deleteDiscoveryThread(threadId: string): Promise<void> {
  const response = await apiFetch(`/api/discovery/threads/${threadId}`, {
    method: 'DELETE',
  })
  if (!response.ok && response.status !== 204) {
    throw await extractStreamError(response)
  }
}

export async function fetchSavedDoctors(): Promise<Array<SavedDoctorItem>> {
  const data = await apiJson<unknown>('/api/discovery/saved-doctors')
  return savedDoctorListResponseSchema.parse(data).items
}

export async function saveDoctorBookmark(
  doctorId: string,
  note?: string,
): Promise<SavedDoctorItem> {
  const data = await apiJson<unknown>('/api/discovery/saved-doctors', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ doctorId, note: note ?? null }),
  })
  return savedDoctorItemSchema.parse(data)
}

export async function removeSavedDoctorBookmark(
  doctorId: string,
): Promise<void> {
  const response = await apiFetch(`/api/discovery/saved-doctors/${doctorId}`, {
    method: 'DELETE',
  })
  if (!response.ok && response.status !== 204) {
    throw await extractStreamError(response)
  }
}

export async function transferGuestSession(): Promise<GuestTransferResponse> {
  const data = await apiJson<unknown>('/api/discovery/guest-transfer', {
    method: 'POST',
  })
  return guestTransferResponseSchema.parse(data)
}
