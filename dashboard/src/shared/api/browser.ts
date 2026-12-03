import { getTMAEnvironment } from '@/shared/tma/environment'
import {
  CSRF_HEADER,
  CSRF_VALUE,
  REFRESH_CONFLICT_BACKOFF,
  REFRESH_PATH,
  withSessionRefresh,
} from './refresh'

export function createBrowserFetch(
  baseUrl = '/api',
  send: typeof fetch = (request, init) => fetch(request, init),
): (request: Request) => Promise<Response> {
  return withSessionRefresh(send, async () => {
    const { isTma } = await getTMAEnvironment()
    const headers = new Headers({ [CSRF_HEADER]: CSRF_VALUE })
    if (isTma) headers.set('X-Sophie-Embed', 'tma')
    const refresh = async () => {
      const response = await send(baseUrl + REFRESH_PATH, {
        method: 'POST',
        credentials: 'include',
        headers,
      })
      void response.body?.cancel()
      return response.status
    }
    let status = await refresh()
    for (const delay of REFRESH_CONFLICT_BACKOFF) {
      if (status !== 409) break
      await new Promise((resolve) => setTimeout(resolve, delay))
      status = await refresh()
    }
    if (status === 409) return 'conflict'
    return status === 200 ? 'refreshed' : 'rejected'
  })
}

export const fetchWithSession = createBrowserFetch()
