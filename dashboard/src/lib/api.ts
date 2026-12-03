import createFetchClient from 'openapi-fetch'
import createClient from 'openapi-react-query'
import { getAuthToken, setAuthToken } from './auth-token'
import { AuthService } from './auth-service'
import { settings } from './settings'
import type { paths } from './api-schema'

const baseUrl = settings.apiBaseUrl

export const api = createFetchClient<paths>({
  baseUrl,
  fetch: fetchWithAuthRetry,
})

export const $api = createClient(api)

export { setAuthToken }

export async function apiFetch(
  input: string | URL | Request,
  init?: RequestInit,
) {
  const request = new Request(input, init)
  const token = getAuthToken()

  if (token && !request.headers.has('Authorization')) {
    request.headers.set('Authorization', `Bearer ${token}`)
  }
  // Ensure CSRF header is present on retried requests
  if (!request.headers.has('X-Requested-With')) {
    request.headers.set('X-Requested-With', 'SophieHub')
  }

  return fetch(request)
}

export const refreshToken = (): Promise<string | null> => {
  return AuthService.refreshToken()
}

async function fetchWithAuthRetry(request: Request): Promise<Response> {
  if (new URL(request.url).pathname.endsWith('/auth/refresh')) {
    return fetch(request)
  }

  const retryRequest = request.clone()
  try {
    const response = await fetch(request)
    if (response.status !== 401) return response

    const newToken = await refreshToken()
    if (!newToken) return response

    retryRequest.headers.set('Authorization', `Bearer ${newToken}`)
    return await fetch(retryRequest)
  } finally {
    if (!retryRequest.bodyUsed) {
      // An aborted request can also error the unused stream branch.
      void retryRequest.body?.cancel().catch(() => undefined)
    }
  }
}

api.use({
  onRequest: ({ request }) => {
    const token = getAuthToken()
    if (token) {
      request.headers.set('Authorization', `Bearer ${token}`)
    }
    // CSRF mitigation: custom headers cannot be set by simple cross-origin requests
    request.headers.set('X-Requested-With', 'SophieHub')
    return request
  },
})
