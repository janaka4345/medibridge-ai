import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  ApiError,
  apiFetch,
  apiJson,
  onConsentRequired,
  setAuthTokenProvider,
} from './api-client'

describe('api-client', () => {
  afterEach(() => {
    setAuthTokenProvider(null)
    vi.restoreAllMocks()
  })

  it('attaches Bearer token from auth token provider and sends same-origin credentials', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    setAuthTokenProvider(async () => 'clerk-session-jwt')

    const data = await apiJson<{ ok: boolean }>('/api/me')
    expect(data).toEqual({ ok: true })
    expect(fetchSpy).toHaveBeenCalledTimes(1)

    const [url, init] = fetchSpy.mock.calls[0]
    expect(url).toBe('/api/me')
    expect(init?.credentials).toBe('same-origin')
    const headers = new Headers(init?.headers)
    expect(headers.get('Authorization')).toBe('Bearer clerk-session-jwt')
    expect(headers.get('Accept')).toBe('application/json')
  })

  it('notifies consent-required listeners when the API returns 428', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: 'Consent is required.' }), {
        status: 428,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    const listener = vi.fn()
    const unsubscribe = onConsentRequired(listener)

    try {
      const response = await apiFetch('/api/consent/verify')
      expect(response.status).toBe(428)
      expect(listener).toHaveBeenCalledTimes(1)
    } finally {
      unsubscribe()
    }
  })

  it('throws ApiError with status and detail on non-OK JSON responses', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: 'Access denied' }), {
        status: 403,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    await expect(apiJson('/api/admin/users')).rejects.toSatisfy(
      (err: unknown) =>
        err instanceof ApiError &&
        err.status === 403 &&
        err.detail === 'Access denied',
    )
  })
})
