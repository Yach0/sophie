import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, renderHook } from '@testing-library/react'
import type * as TanStackRouter from '@tanstack/react-router'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { requireAnonymous, requireSession, safeRedirect } from './guards'
import { sessionQueryOptions, useLogoutMutation } from './api'
import { readWidgetLogin } from './widget'
import { removeObsoleteCredentials } from './credential-cleanup'

const { get, post, navigate, invalidate, getTMAEnvironment } = vi.hoisted(
  () => ({
    get: vi.fn(),
    post: vi.fn(),
    navigate: vi.fn(),
    invalidate: vi.fn(),
    getTMAEnvironment: vi.fn(),
  }),
)
vi.mock('@/shared/api/client', () => ({ api: { GET: get, POST: post } }))
vi.mock('@tanstack/react-router', async (importOriginal) => ({
  ...(await importOriginal<typeof TanStackRouter>()),
  useRouter: () => ({ navigate, invalidate }),
}))
vi.mock('@/shared/tma/environment', () => ({ getTMAEnvironment }))

const signedIn = {
  user_iid: 'one',
  user_tid: 1,
  first_name: 'Test',
  last_name: null,
  username: null,
  is_operator: false,
  scopes: [],
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
  vi.useRealTimers()
})

describe('session queries and route guards', () => {
  it('treats a 401 as anonymous and allows the widget callback through the public guard', async () => {
    get.mockResolvedValue({ response: new Response(null, { status: 401 }) })
    const queryClient = new QueryClient()
    expect(await queryClient.fetchQuery(sessionQueryOptions())).toBeNull()
    await expect(
      requireAnonymous(queryClient, undefined),
    ).resolves.toBeUndefined()
    expect(
      readWidgetLogin({
        id: '123',
        auth_date: 1731400000,
        first_name: 'Test',
        hash: 'd'.repeat(64),
      }),
    ).toMatchObject({ id: 123, first_name: 'Test' })
    expect(readWidgetLogin({ id: ['1', '2'] })).toBeUndefined()
  })

  it('redirects signed-out workspace visits to login with a safe return path', async () => {
    get.mockResolvedValue({ response: new Response(null, { status: 401 }) })
    await expect(
      requireSession(new QueryClient(), '/chats/one/notes'),
    ).rejects.toMatchObject({
      options: { to: '/login', search: { redirect: '/chats/one/notes' } },
    })
  })

  it.each([null, signedIn])(
    'verifies the cookie session after exchanging Telegram Mini App data (%j)',
    async (session) => {
      getTMAEnvironment.mockResolvedValue({ isTma: true, initData: 'example' })
      post.mockResolvedValue({ response: new Response() })
      get.mockResolvedValueOnce({
        response: new Response(null, { status: 401 }),
      })
      get.mockResolvedValueOnce(
        session
          ? { data: session, response: new Response() }
          : { response: new Response(null, { status: 401 }) },
      )

      const guarded = requireSession(new QueryClient(), '/chats/one')
      if (session) await expect(guarded).resolves.toEqual(session)
      else
        await expect(guarded).rejects.toMatchObject({
          options: {
            to: '/login',
            search: { redirect: '/chats/one', embed_cookie_blocked: 1 },
          },
        })
      expect(post).toHaveBeenCalledExactlyOnceWith('/v1/auth/login/tma', {
        body: { initData: 'example' },
      })
      expect(get).toHaveBeenCalledTimes(2)
    },
  )

  it('retries browser session query conflicts with bounded backoff', async () => {
    vi.useFakeTimers()
    get.mockResolvedValue({ response: new Response(null, { status: 409 }) })
    const result = requireSession(new QueryClient(), '/operator').catch(
      (error: unknown) => error,
    )
    await vi.advanceTimersByTimeAsync(149)
    expect(get).toHaveBeenCalledTimes(1)
    await vi.advanceTimersByTimeAsync(1)
    expect(get).toHaveBeenCalledTimes(2)
    await vi.advanceTimersByTimeAsync(399)
    expect(get).toHaveBeenCalledTimes(2)
    await vi.advanceTimersByTimeAsync(1)
    expect(get).toHaveBeenCalledTimes(3)
    expect(await result).toMatchObject({ status: 409 })
  })

  it('returns an authenticated session and redirects it away from public routes', async () => {
    get.mockResolvedValue({ response: new Response(), data: signedIn })
    const queryClient = new QueryClient()
    await expect(requireSession(queryClient, '/')).resolves.toEqual(signedIn)
    await expect(
      requireAnonymous(queryClient, '/federations'),
    ).rejects.toMatchObject({
      options: { href: '/federations' },
    })
    await expect(
      requireAnonymous(queryClient, '//other.example'),
    ).rejects.toMatchObject({
      options: { href: '/' },
    })
  })

  it('rejects external, encoded, API, and sign-in destinations', () => {
    for (const path of [
      '//example.com',
      '/%2fexample.com',
      '/%5cexample.com',
      '/\\example.com',
      '/foo/../login',
      '/api/health',
      '/widget-login',
      'https://example.com',
    ]) {
      expect(safeRedirect(path)).toBeUndefined()
    }
    expect(safeRedirect('/chats/one/notes?q=hello#result')).toBe(
      '/chats/one/notes?q=hello#result',
    )
  })

  it('surfaces upstream errors', async () => {
    get.mockResolvedValue({
      response: new Response(null, { status: 502 }),
      error: { code: 'failed', message: 'Backend unavailable' },
    })
    await expect(
      new QueryClient().fetchQuery(sessionQueryOptions()),
    ).rejects.toMatchObject({
      status: 502,
      message: 'Backend unavailable',
    })
    expect(get).toHaveBeenCalledTimes(1)
  })
})

it('logs out, clears user-scoped cached data, and updates the router', async () => {
  post.mockResolvedValue({ response: new Response(null, { status: 204 }) })
  const queryClient = new QueryClient()
  queryClient.setQueryData(['session'], signedIn)
  queryClient.setQueryData(['chats'], ['private'])
  function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    )
  }
  const { result } = renderHook(useLogoutMutation, { wrapper: Wrapper })

  await act(() => result.current.mutateAsync())

  expect(post).toHaveBeenCalledWith('/v1/auth/logout')
  expect(queryClient.getQueryCache().getAll()).toEqual([])
  expect(navigate).toHaveBeenCalledWith({
    to: '/login',
    search: {},
    replace: true,
  })
  expect(invalidate).toHaveBeenCalledOnce()
})

it('discards credentials written by older dashboard versions and preserves preferences', () => {
  localStorage.setItem('access_token', 'old')
  localStorage.setItem('refresh_token', 'old')
  sessionStorage.setItem('sh_rt', 'old')
  localStorage.setItem('vite-ui-theme', 'dark')

  try {
    removeObsoleteCredentials()
    expect(localStorage.getItem('access_token')).toBeNull()
    expect(localStorage.getItem('refresh_token')).toBeNull()
    expect(sessionStorage.getItem('sh_rt')).toBeNull()
    expect(localStorage.getItem('vite-ui-theme')).toBe('dark')
  } finally {
    localStorage.clear()
    sessionStorage.clear()
  }
})
