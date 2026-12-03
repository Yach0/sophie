// @vitest-environment node
import { afterEach, expect, it, vi } from 'vitest'
import { proxyApiRequest } from './upstream.server'

afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

it('streams binary data through the configured backend and preserves distinct cookies', async () => {
  vi.stubEnv('API_INTERNAL_URL', 'http://internal.test:8075')
  const body = Uint8Array.of(0, 100, 255)
  const headers = new Headers({ 'content-type': 'application/octet-stream' })
  headers.append('set-cookie', 'sophie_access=a; HttpOnly; Path=/')
  headers.append('set-cookie', 'sophie_refresh=b; HttpOnly; Path=/')
  const upstream = vi.fn(
    async (url: URL, init: RequestInit & { duplex: 'half' }) => {
      const request = new Request(url, init)
      expect(request.url).toBe('http://internal.test:8075/v1/echo?value=a%26b')
      expect(request.headers.get('cookie')).toBe('sophie_access=old')
      expect(request.headers.get('x-requested-with')).toBe('SophieHub')
      expect(request.headers.get('x-sophie-embed')).toBe('tma')
      expect(request.headers.get('connection')).toBeNull()
      expect(new Uint8Array(await request.arrayBuffer())).toEqual(body)
      return new Response(body, { status: 201, headers })
    },
  )
  vi.stubGlobal('fetch', upstream)
  const response = await proxyApiRequest(
    new Request('https://dashboard.test/api/v1/echo?value=a%26b', {
      method: 'POST',
      headers: {
        cookie: 'sophie_access=old',
        'x-requested-with': 'SophieHub',
        'x-sophie-embed': 'tma',
        'content-type': 'application/octet-stream',
        connection: 'close',
      },
      body,
    }),
  )

  expect(response.status).toBe(201)
  expect(response.headers.getSetCookie()).toEqual(headers.getSetCookie())
  expect(new Uint8Array(await response.arrayBuffer())).toEqual(body)
})

it('keeps network failure details out of the gateway response', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockRejectedValue(new Error('internal.test is unavailable')),
  )
  const response = await proxyApiRequest(
    new Request('https://dashboard.test/api/health'),
  )

  expect(response.status).toBe(502)
  expect(await response.json()).toMatchObject({ code: 'bad_gateway' })
})
