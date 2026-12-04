export type AuthTokenProvider = () => Promise<string | null>

let authTokenProvider: AuthTokenProvider | null = null
const consentRequiredListeners = new Set<() => void>()

export class ApiError extends Error {
  readonly status: number
  readonly detail: string

  constructor(status: number, detail: string) {
    super(detail)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

export function setAuthTokenProvider(provider: AuthTokenProvider | null): void {
  authTokenProvider = provider
}

export function onConsentRequired(listener: () => void): () => void {
  consentRequiredListeners.add(listener)
  return () => {
    consentRequiredListeners.delete(listener)
  }
}

export function notifyConsentRequired(): void {
  for (const listener of consentRequiredListeners) {
    listener()
  }
}

export async function apiFetch(
  input: string,
  init: RequestInit = {},
): Promise<Response> {
  const headers = new Headers(init.headers)
  if (!headers.has('Accept')) {
    headers.set('Accept', 'application/json')
  }

  if (!headers.has('Authorization') && authTokenProvider !== null) {
    const token = await authTokenProvider()
    if (token) {
      headers.set('Authorization', `Bearer ${token}`)
    }
  }

  const response = await fetch(input, {
    ...init,
    credentials: init.credentials ?? 'same-origin',
    headers,
  })

  if (response.status === 428) {
    notifyConsentRequired()
  }

  return response
}

async function extractErrorDetail(response: Response): Promise<string> {
  const fallback = `Request failed with status ${response.status}`
  try {
    const body: unknown = await response.json()
    if (
      typeof body === 'object' &&
      body !== null &&
      'detail' in body &&
      typeof body.detail === 'string' &&
      body.detail.trim().length > 0
    ) {
      return body.detail
    }
    return fallback
  } catch {
    return fallback
  }
}

export async function apiJson<T>(
  input: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await apiFetch(input, init)
  if (!response.ok) {
    const detail = await extractErrorDetail(response)
    throw new ApiError(response.status, detail)
  }
  return (await response.json()) as T
}
