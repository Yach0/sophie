import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { createBrowserFetch } from './browser'
import { ApiError, getApiErrorMessage, isApiErrorStatus } from './errors'
import { resolveMediaUrl } from './media'

const { getTMAEnvironment } = vi.hoisted(() => ({ getTMAEnvironment: vi.fn() }))
vi.mock('@/shared/tma/environment', () => ({ getTMAEnvironment }))
vi.mock('@tanstack/react-start', () => ({
  createIsomorphicFn: () => ({
    server: () => ({ client: (resolve: () => unknown) => resolve }),
  }),
}))

const origin = 'http://localhost:3000'

beforeEach(() => {
  getTMAEnvironment.mockReset()
  getTMAEnvironment.mockResolvedValue({ isTma: false })
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('cookie API client', () => {
  it('uses the same-origin v1 proxy, includes cookies and sends the CSRF header', async () => {
    const NativeRequest = globalThis.Request
    class BrowserRequest extends NativeRequest {
      constructor(input: RequestInfo | URL, init?: RequestInit) {
        super(typeof input === 'string' ? new URL(input, origin) : input, init)
      }
    }
    vi.stubGlobal('Request', BrowserRequest)
    const send = vi.fn((request: Request) =>
      Promise.resolve(
        request.url.endsWith('/nonce')
          ? new Response(null, { status: 204 })
          : Response.json({}),
      ),
    )
    vi.stubGlobal('fetch', send)

    const { api } = await import('./client')
    await api.GET('/v1/config')
    await api.POST('/v1/auth/widget/nonce')
    await api.POST('/v1/auth/login/widget', {
      body: { id: 1, auth_date: 1, first_name: 'Test', hash: 'd'.repeat(64) },
    })

    const configRequest = send.mock.calls[0]?.[0]
    expect(configRequest?.url).toBe(origin + '/api/v1/config')
    expect(
      send.mock.calls.map(([request]) => new URL(request.url).pathname),
    ).toEqual([
      '/api/v1/config',
      '/api/v1/auth/widget/nonce',
      '/api/v1/auth/login/widget',
    ])
    for (const [request] of send.mock.calls) {
      expect(request.credentials).toBe('include')
      expect(request.headers.get('X-Requested-With')).toBe('SophieHub')
    }
  })

  it('shares refresh across parallel 401s, including a late 401, and replays request bodies', async () => {
    let refreshes = 0
    let lateResponse: (response: Response) => void = () => {}
    const attempts: Array<string> = []
    const send = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = new Request(input, init)
      const path = new URL(request.url).pathname
      if (path.endsWith('/refresh')) {
        refreshes++
        expect(request.credentials).toBe('include')
        expect(request.headers.get('X-Requested-With')).toBe('SophieHub')
        return Response.json({})
      }
      attempts.push(await request.text())
      if (attempts.length === 2) {
        return new Promise<Response>((resolve) => {
          lateResponse = resolve
        })
      }
      return new Response(null, { status: refreshes ? 200 : 401 })
    })
    const fetchWithSession = createBrowserFetch(origin + '/api', send)
    const push = (body: string) =>
      fetchWithSession(
        new Request(origin + '/api/v1/chats/sync', { method: 'POST', body }),
      )
    const early = push('early')
    const late = push('late')
    expect((await early).status).toBe(200)
    lateResponse(new Response(null, { status: 401 }))
    expect((await late).status).toBe(200)
    expect(refreshes).toBe(1)
    expect(attempts).toEqual(['early', 'late', 'early', 'late'])
  })

  it('retries refresh after 150 ms and 400 ms and identifies embedded requests', async () => {
    vi.useFakeTimers()
    getTMAEnvironment.mockResolvedValue({ isTma: true })
    const send = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(new Response(null, { status: 409 }))
      .mockResolvedValueOnce(new Response(null, { status: 409 }))
      .mockResolvedValueOnce(new Response(null, { status: 200 }))
      .mockResolvedValueOnce(Response.json({}))
    const fetchWithSession = createBrowserFetch(origin + '/api', send)
    const result = fetchWithSession(new Request(origin + '/api/v1/auth/me'))

    await vi.advanceTimersByTimeAsync(149)
    expect(send).toHaveBeenCalledTimes(2)
    await vi.advanceTimersByTimeAsync(1)
    expect(send).toHaveBeenCalledTimes(3)
    await vi.advanceTimersByTimeAsync(399)
    expect(send).toHaveBeenCalledTimes(3)
    await vi.advanceTimersByTimeAsync(1)
    expect((await result).status).toBe(200)
    expect(send).toHaveBeenCalledTimes(5)
    for (const [url, init] of send.mock.calls.slice(1, 4)) {
      expect(url).toBe(origin + '/api/v1/auth/refresh')
      expect(new Headers(init.headers).get('X-Sophie-Embed')).toBe('tma')
    }
  })

  it('returns a transient conflict when the refresh retries are exhausted', async () => {
    vi.useFakeTimers()
    const send = vi
      .fn()
      .mockImplementation((input) =>
        Promise.resolve(
          new Response(null, { status: typeof input === 'string' ? 409 : 401 }),
        ),
      )
    const fetchWithSession = createBrowserFetch(origin + '/api', send)
    const result = fetchWithSession(new Request(origin + '/api/v1/auth/me'))

    await vi.advanceTimersByTimeAsync(550)
    expect((await result).status).toBe(409)
    expect(send).toHaveBeenCalledTimes(4)
  })

  it('skips refresh for login and refresh requests and stops after a rejected rotation', async () => {
    const send = vi.fn(() =>
      Promise.resolve(new Response(null, { status: 401 })),
    )
    const fetchWithSession = createBrowserFetch(origin + '/api', send)

    for (const path of [
      '/v1/auth/login/operator',
      '/v1/auth/refresh',
      '/v1/auth/widget/nonce',
    ]) {
      await fetchWithSession(new Request(origin + '/api' + path))
    }
    expect(send).toHaveBeenCalledTimes(3)
    expect(
      (await fetchWithSession(new Request(origin + '/api/v1/auth/me'))).status,
    ).toBe(401)
    expect(send).toHaveBeenCalledTimes(5)
  })

  it('reads structured errors and resolves backend media paths through the proxy', () => {
    const error = new ApiError(403, {
      code: 'forbidden',
      message: 'Access denied',
      detail: { chat: 'example' },
    })
    expect(getApiErrorMessage(error)).toBe('Access denied')
    expect(isApiErrorStatus(error, 403)).toBe(true)
    expect(error.detail).toEqual({ chat: 'example' })
    expect(resolveMediaUrl('/v1/telegram/media/proxy/file')).toBe(
      '/api/v1/telegram/media/proxy/file',
    )
  })
})
