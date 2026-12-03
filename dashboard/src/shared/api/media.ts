import { fetchWithSession } from './browser'
import { CSRF_HEADER, CSRF_VALUE } from './refresh'

const backendProxy = '/v1/telegram/media/proxy/'

export function resolveMediaUrl(
  path: string | null | undefined,
): string | null {
  if (!path) return null
  return path.startsWith(backendProxy) ? '/api' + path : path
}

export function fetchMediaAsset(path: string): Promise<Response> {
  const url = new URL(path, window.location.origin)
  if (
    url.origin !== window.location.origin ||
    !url.pathname.startsWith('/api' + backendProxy)
  ) {
    return fetch(url)
  }
  return fetchWithSession(
    new Request(url, {
      credentials: 'include',
      headers: { [CSRF_HEADER]: CSRF_VALUE },
    }),
  )
}
