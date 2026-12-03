import { QueryClientProvider } from '@tanstack/react-query'
import type { QueryClient } from '@tanstack/react-query'
import { createMemoryHistory, RouterProvider } from '@tanstack/react-router'
import type * as TmaSdk from '@tma.js/sdk'
import createClient from 'openapi-fetch'
import createQueryClient from 'openapi-react-query'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { StrictMode } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { getRouter } from '@/router'
import { TMAProvider } from '@/shared/tma'

const { get, post, getTMAEnvironment, openLinkFp } = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  getTMAEnvironment: vi.fn(),
  openLinkFp: vi.fn(),
}))
vi.mock('@/shared/api/client', () => {
  const api = Object.assign(createClient(), { GET: get, POST: post })
  return { api, $api: createQueryClient(api) }
})
vi.mock('@tma.js/sdk', async (importOriginal) => ({
  ...(await importOriginal<typeof TmaSdk>()),
  openLinkFp,
}))
vi.mock('@/shared/tma/environment', () => ({
  getTMAEnvironment,
  outsideTelegram: { isTma: false },
}))
vi.mock('@/components/auth/telegram-login-widget', () => ({
  TelegramLoginWidget: () => <button type="button">Telegram widget</button>,
}))
vi.mock('./__root', async () => {
  const { createRootRouteWithContext, Outlet } =
    await import('@tanstack/react-router')
  const root = createRootRouteWithContext<{ queryClient: QueryClient }>()({
    component: TestRoot,
  })
  function TestRoot() {
    const { queryClient } = root.useRouteContext()
    return (
      <QueryClientProvider client={queryClient}>
        <TMAProvider>
          <Outlet />
        </TMAProvider>
      </QueryClientProvider>
    )
  }
  return { Route: root }
})

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
  getTMAEnvironment.mockResolvedValue({ isTma: false })
  get.mockImplementation((path: string) =>
    Promise.resolve(
      path === '/v1/config'
        ? {
            response: new Response(),
            data: { telegram_bot_username: 'test_bot' },
          }
        : { response: new Response(null, { status: 401 }) },
    ),
  )
})

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
  vi.restoreAllMocks()
})

async function load(path: string) {
  const router = getRouter()
  router.update({
    context: router.options.context,
    history: createMemoryHistory({ initialEntries: [path] }),
  })
  await router.load()
  return router
}

it('waits for the widget nonce and lets the user retry a failed request', async () => {
  post
    .mockResolvedValueOnce({ response: new Response(null, { status: 503 }) })
    .mockResolvedValueOnce({ response: new Response(null, { status: 204 }) })
  const router = await load('/login')
  expect(post).not.toHaveBeenCalled()
  render(<RouterProvider router={router} />)

  expect((await screen.findByRole('alert')).textContent).toBe(
    'Could not prepare Telegram sign-in.',
  )
  expect(screen.queryByRole('button', { name: 'Telegram widget' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
  expect(
    await screen.findByRole('button', { name: 'Telegram widget' }),
  ).toBeTruthy()
  expect(post.mock.calls).toEqual([
    ['/v1/auth/widget/nonce'],
    ['/v1/auth/widget/nonce'],
  ])
})

it('exchanges the widget callback once on mount and explains a rejected nonce', async () => {
  const hash = 'd'.repeat(64)
  const router = await load(
    '/widget-login?' +
      new URLSearchParams({
        id: '123',
        auth_date: '1731400000',
        first_name: 'Test',
        hash,
        redirect: '/chats/one',
      }),
  )
  expect(post).not.toHaveBeenCalled()
  expect(renderToString(<RouterProvider router={router} />)).toContain(
    'Signing in with Telegram',
  )
  expect(post).not.toHaveBeenCalled()
  post.mockResolvedValue({ response: new Response(null, { status: 403 }) })
  render(
    <StrictMode>
      <RouterProvider router={router} />
    </StrictMode>,
  )

  expect((await screen.findByRole('alert')).textContent).toContain(
    'Start a new sign-in from the login page.',
  )
  expect(post).toHaveBeenCalledExactlyOnceWith('/v1/auth/login/widget', {
    body: { id: 123, auth_date: 1731400000, first_name: 'Test', hash },
  })
  expect(
    screen
      .getByRole('link', { name: 'Try signing in again' })
      .getAttribute('href'),
  ).toBe('/login?redirect=%2Fchats%2Fone')
})

it('links out to normal login when Telegram’s browser blocks cookies', async () => {
  getTMAEnvironment.mockResolvedValue({ isTma: true, initData: 'example' })
  openLinkFp.mockReturnValue({ _tag: 'Right' })
  const router = await load(
    '/login?embed_cookie_blocked=1&redirect=%2Fchats%2Fone',
  )
  render(<RouterProvider router={router} />)

  expect((await screen.findByRole('alert')).textContent).toContain(
    'blocked sign-in cookies',
  )
  const link = screen.getByRole('link', { name: 'Open in browser' })
  expect(link.getAttribute('href')).toBe('/login?redirect=%2Fchats%2Fone')
  expect(link.getAttribute('target')).toBe('_blank')
  await waitFor(() => expect(getTMAEnvironment).toHaveBeenCalled())
  await waitFor(() => {
    fireEvent.click(link)
    expect(openLinkFp).toHaveBeenCalledWith(
      new URL('/login?redirect=%2Fchats%2Fone', window.location.href).href,
    )
  })
  expect(post).not.toHaveBeenCalled()
})
