import { appendResponseHeader, getRequest } from '@tanstack/react-start/server'
import {
  CSRF_HEADER,
  CSRF_VALUE,
  REFRESH_PATH,
  withSessionRefresh,
} from './refresh'
import { proxyHeaders, upstreamUrl } from './upstream.server'

const requestFetches = new WeakMap<
  Request,
  (request: Request) => Promise<Response>
>()

function createServerFetch(
  incoming: Request,
): (request: Request) => Promise<Response> {
  const cookies = new Map<string, string>()
  for (const part of (incoming.headers.get('cookie') ?? '').split(';')) {
    const assignment = part.trim()
    const separator = assignment.indexOf('=')
    if (separator > 0) cookies.set(assignment.slice(0, separator), assignment)
  }

  function send(request: Request): Promise<Response> {
    const { pathname, search } = new URL(request.url)
    const headers = proxyHeaders(incoming.headers)
    headers.delete('content-type')
    for (const [name, value] of request.headers) headers.set(name, value)
    if (cookies.size) headers.set('cookie', [...cookies.values()].join('; '))
    const init: RequestInit & { duplex: 'half' } = {
      method: request.method,
      headers,
      body: request.body,
      duplex: 'half',
      redirect: 'manual',
      signal: request.signal,
    }
    return fetch(upstreamUrl(pathname, search), init)
  }

  async function sendWithCookies(request: Request): Promise<Response> {
    const response = await send(request)
    const received = response.headers.getSetCookie()
    for (const cookie of received) {
      const assignment = cookie.split(';', 1)[0] ?? ''
      const separator = assignment.indexOf('=')
      if (separator > 0) cookies.set(assignment.slice(0, separator), assignment)
    }
    if (received.length) appendResponseHeader('set-cookie', received)
    return response
  }

  return withSessionRefresh(sendWithCookies, async () => {
    if (!cookies.size) return 'rejected'
    const response = await sendWithCookies(
      new Request('http://sophie.internal' + REFRESH_PATH, {
        method: 'POST',
        headers: { [CSRF_HEADER]: CSRF_VALUE },
      }),
    )
    void response.body?.cancel()
    // An SSR request cannot observe a cookie rotated in another tab.
    if (response.status === 409) return 'conflict'
    return response.status === 200 && response.headers.getSetCookie().length > 0
      ? 'refreshed'
      : 'rejected'
  })
}

export function fetchForRequest(request: Request): Promise<Response> {
  const incoming = getRequest()
  let send = requestFetches.get(incoming)
  if (!send) {
    send = createServerFetch(incoming)
    requestFetches.set(incoming, send)
  }
  return send(request)
}
