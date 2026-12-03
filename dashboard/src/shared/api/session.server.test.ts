// @vitest-environment node
import { QueryClient } from '@tanstack/react-query'
import { isRedirect } from '@tanstack/react-router'
import { afterEach, expect, it, vi } from 'vitest'
import { requireSession } from '@/features/auth/guards'
import { ApiError } from './errors'

const { getRequest, appendResponseHeader } = vi.hoisted(() => ({
  getRequest: vi.fn(),
  appendResponseHeader: vi.fn(),
}))
vi.mock('@tanstack/react-start/server', () => ({
  getRequest,
  appendResponseHeader,
}))
vi.mock('@tanstack/react-start', () => ({
  createIsomorphicFn: () => ({
    server: (resolve: () => unknown) => ({ client: () => resolve }),
    client: () => () => undefined,
  }),
}))

afterEach(() => vi.unstubAllGlobals())

it('surfaces an upstream refresh conflict during SSR without redirecting to login', async () => {
  getRequest.mockReturnValue(
    new Request('https://dashboard.test/operator', {
      headers: { cookie: 'sophie_refresh=old' },
    }),
  )
  const upstream = vi.fn((url: URL) =>
    Promise.resolve(
      new Response(null, {
        status: url.pathname.endsWith('/refresh') ? 409 : 401,
      }),
    ),
  )
  vi.stubGlobal('fetch', upstream)

  const result = await requireSession(new QueryClient(), '/operator').catch(
    (error: unknown) => error,
  )

  expect(result).toBeInstanceOf(ApiError)
  expect(result).toHaveProperty('status', 409)
  expect(isRedirect(result)).toBe(false)
  expect(upstream.mock.calls.map(([url]) => url.pathname)).toEqual([
    '/v1/auth/me',
    '/v1/auth/refresh',
  ])
})
