import createFetchClient from 'openapi-fetch'
import createClient from 'openapi-react-query'
import { getAuthToken, setAuthToken } from './auth-token'
import { AuthService } from './auth-service'
import { settings } from './settings'
import type { paths } from './api-schema'

const baseUrl = settings.apiBaseUrl

export const api = createFetchClient<paths>({
  baseUrl,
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
  onResponse: async ({ response, request }) => {
    if (response.status === 401 && !request.url.includes('/auth/refresh')) {
      const newToken = await refreshToken()
      if (newToken) {
        const newRequest = new Request(request.url, request)
        newRequest.headers.set('Authorization', `Bearer ${newToken}`)
        return apiFetch(newRequest)
      }
    }
    return response
  },
})
