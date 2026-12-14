/**
 * The single HTTP client.
 *
 * Everything the app sends goes through here so that auth headers, the error
 * envelope and network-failure handling exist in exactly one place.
 */

import { activeLocale, translate } from '@/i18n'
import { shrinkImagesIn, UnreadableFileError } from '@/utils/shrinkImage'
import type { ApiErrorPayload } from '@/types/api'

const TOKEN_STORAGE_KEY = 'south.auth.token'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly fields: { field: string; message: string }[]
  readonly missing: string[]
  readonly retryAfterSeconds: number | null

  constructor(status: number, payload: ApiErrorPayload | null, fallback: string) {
    super(payload?.error?.message ?? fallback)
    this.name = 'ApiError'
    this.status = status
    this.code = payload?.error?.code ?? 'unknown_error'
    this.fields = payload?.error?.details?.fields ?? []
    this.missing = payload?.error?.details?.missing ?? []
    this.retryAfterSeconds = payload?.error?.details?.retry_after_seconds ?? null
  }

  /** True when the request never reached the server. */
  get isNetworkError(): boolean {
    return this.status === 0
  }

  get isUnauthorized(): boolean {
    return this.status === 401
  }
}

const VIEW_AS_KEY = 'south.viewAs'

/** An administrator's look at, or a manager's edit of, an owner's account. */
export interface ViewAsSession {
  token: string
  userId: string
  name: string | null
  expiresAt: string
  /** Saving is allowed (a manager's session); the server decides either way. */
  canEdit?: boolean
}

/**
 * Kept in this tab's session storage, apart from the administrator's own
 * session: the other tabs stay the administrator's, and closing the tab or
 * ending the view returns to it. The server refuses any change made with a
 * read-only one, and the owner's password and deletion with either.
 */
export const viewAsStorage = {
  get(): ViewAsSession | null {
    try {
      const raw = window.sessionStorage.getItem(VIEW_AS_KEY)
      if (!raw) return null
      const session = JSON.parse(raw) as ViewAsSession
      if (new Date(session.expiresAt).getTime() <= Date.now()) {
        window.sessionStorage.removeItem(VIEW_AS_KEY)
        return null
      }
      return session
    } catch {
      return null
    }
  },
  start(session: ViewAsSession): boolean {
    try {
      window.sessionStorage.setItem(VIEW_AS_KEY, JSON.stringify(session))
      return true
    } catch {
      return false
    }
  },
  end(): void {
    try {
      window.sessionStorage.removeItem(VIEW_AS_KEY)
    } catch {
      /* ignore */
    }
  },
}

export const tokenStorage = {
  get(): string | null {
    const viewing = viewAsStorage.get()
    if (viewing) return viewing.token
    try {
      return window.localStorage.getItem(TOKEN_STORAGE_KEY)
    } catch {
      // Private browsing modes can throw on storage access.
      return null
    }
  },
  set(token: string): void {
    try {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token)
    } catch {
      /* non-fatal: the session simply will not survive a reload */
    }
  },
  clear(): void {
    // Signing out of a read-only view ends the view, not the administrator's
    // own session.
    if (viewAsStorage.get()) {
      viewAsStorage.end()
      return
    }
    try {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY)
    } catch {
      /* ignore */
    }
  },
}

/**
 * The headers every request carries: the session, and the language.
 *
 * `Accept-Language` is sent explicitly because the browser's own header is
 * the wrong answer. It says what the *browser* was configured for, and this
 * site lets someone choose Arabic or English for themselves — so an English
 * browser on the Arabic site was sending `en-US,en;q=0.9`, and the API
 * dutifully replied in English. Ordering a product on the Arabic site
 * confirmed it in English.
 *
 * Read at call time, not at module load, so switching language takes effect
 * on the next request rather than the next reload.
 */
function baseHeaders(): Record<string, string> {
  const headers: Record<string, string> = { 'Accept-Language': activeLocale() }
  const token = tokenStorage.get()
  if (token) headers.Authorization = `Bearer ${token}`
  return headers
}

type Query = Record<string, string | number | boolean | undefined | null>

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  /** Encoded here as JSON. An object, never a string: passing
   *  JSON.stringify(...) would encode it twice and the API would answer 422. */
  body?: object
  query?: Query
  formData?: FormData
  signal?: AbortSignal
}

function buildUrl(path: string, query?: Query): string {
  const url = new URL(path, window.location.origin)
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== null && value !== '') {
        url.searchParams.set(key, String(value))
      }
    }
  }
  return url.pathname + url.search
}

/** Raised so callers can react to an expired or revoked session. */
export const UNAUTHORIZED_EVENT = 'south:unauthorized'

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, query, formData, signal } = options

  const headers = baseHeaders()
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  // Every upload passes here, so this is the one place photos are shrunk.
  let form: FormData | undefined
  try {
    form = formData ? await shrinkImagesIn(formData) : undefined
  } catch (cause) {
    if (cause instanceof UnreadableFileError) {
      throw new ApiError(0, null, translate(activeLocale(), 'images.photoUnreadable'))
    }
    throw cause
  }

  let response: Response
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
      signal,
    })
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === 'AbortError') throw cause
    throw new ApiError(0, null, translate(activeLocale(), 'api.networkError'))
  }

  if (response.status === 204) return undefined as T

  const isJson = response.headers.get('content-type')?.includes('application/json')
  const payload: unknown = isJson ? await response.json() : await response.text()

  if (!response.ok) {
    const error = new ApiError(
      response.status,
      isJson ? (payload as ApiErrorPayload) : null,
      translate(activeLocale(), 'api.unexpectedError'),
    )
    if (error.isUnauthorized) {
      tokenStorage.clear()
      window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT))
    }
    throw error
  }

  return payload as T
}

/**
 * For endpoints that return a file body rather than JSON (e.g. the admin
 * verification-document download) — `apiRequest` always decodes as
 * JSON/text, which would corrupt binary content.
 */
export async function apiDownload(path: string): Promise<{ blob: Blob; filename: string | null }> {
  const headers = baseHeaders()

  let response: Response
  try {
    response = await fetch(buildUrl(path), { headers })
  } catch {
    throw new ApiError(0, null, translate(activeLocale(), 'api.networkError'))
  }

  if (!response.ok) {
    const isJson = response.headers.get('content-type')?.includes('application/json')
    const payload = isJson ? ((await response.json()) as ApiErrorPayload) : null
    const error = new ApiError(response.status, payload, translate(activeLocale(), 'api.unexpectedError'))
    if (error.isUnauthorized) {
      tokenStorage.clear()
      window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT))
    }
    throw error
  }

  return { blob: await response.blob(), filename: filenameFrom(response.headers) }
}

/**
 * The real name from `filename*` (RFC 6266), which is how the API sends a
 * name in Arabic, falling back to the ASCII `filename` beside it.
 */
function filenameFrom(headers: Headers): string | null {
  const disposition = headers.get('content-disposition') ?? ''
  const encoded = disposition.match(/filename\*=UTF-8''([^;]+)/i)?.[1]
  if (encoded) {
    try {
      return decodeURIComponent(encoded)
    } catch {
      /* a malformed name: the plain one below will do */
    }
  }
  return disposition.match(/filename="?([^";]+)"?/)?.[1] ?? null
}
