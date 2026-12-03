import { afterAll, afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './api'
import { clearTokens, setTokens } from './auth-token'

const send = vi.hoisted(() => {
  const mockFetch = vi.fn<(request: Request) => Promise<Response>>()
  vi.stubGlobal('fetch', mockFetch)
  return mockFetch
})

vi.mock('./settings', () => ({
  settings: { apiBaseUrl: 'https://sophie.test/api' },
}))

afterEach(() => {
  clearTokens()
  send.mockReset()
})

afterAll(() => vi.unstubAllGlobals())

describe('authenticated API requests', () => {
  it('resends a mutation body after refreshing an expired token', async () => {
    setTokens('expired-token', 'refresh-token')
    const body = { enabled: true }
    send
      .mockImplementationOnce(async (request) => {
        expect(request.headers.get('Authorization')).toBe(
          'Bearer expired-token',
        )
        expect(await request.json()).toEqual(body)
        return Response.json({ detail: 'Expired token' }, { status: 401 })
      })
      .mockImplementationOnce(async (request) => {
        expect(new URL(request.url).pathname).toBe('/api/auth/refresh')
        expect(await request.json()).toEqual({ refresh_token: 'refresh-token' })
        return Response.json({
          access_token: 'new-token',
          refresh_token: 'new-refresh-token',
        })
      })
      .mockImplementationOnce(async (request) => {
        expect(request.method).toBe('PATCH')
        expect(request.headers.get('Authorization')).toBe('Bearer new-token')
        expect(request.headers.get('X-Requested-With')).toBe('SophieHub')
        expect(await request.json()).toEqual(body)
        return Response.json(body)
      })

    const result = await api.PATCH('/notes/pmnotes/{chat_iid}', {
      params: { path: { chat_iid: 'test-chat' } },
      body,
    })

    expect(result.data).toEqual(body)
    expect(send).toHaveBeenCalledTimes(3)
  })

  it('does not retry the refresh request when its credentials are rejected', async () => {
    setTokens('expired-token', 'refresh-token')
    send.mockResolvedValue(
      Response.json({ detail: 'Invalid refresh token' }, { status: 401 }),
    )

    const result = await api.POST('/auth/refresh', {
      body: { refresh_token: 'refresh-token' },
    })

    expect(result.response.status).toBe(401)
    expect(send).toHaveBeenCalledOnce()
  })
})
