import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  cleanup,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import {
  disableableCommandsQueryOptions,
  disabledCommandsQueryOptions,
} from './api'
import { CommandSettings } from './command-settings'

const { get, put } = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn() }))
vi.mock('@/shared/api/client', () => ({ api: { GET: get, PUT: put } }))

function showCommands(canChangeInfo = true, disabled = ['info']) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  })
  client.setQueryData(disableableCommandsQueryOptions().queryKey, {
    disableable: ['notes', 'info'],
  })
  client.setQueryData(disabledCommandsQueryOptions('chat').queryKey, {
    disabled,
  })
  render(
    <QueryClientProvider client={client}>
      <CommandSettings chatIid="chat" canChangeInfo={canChangeInfo} />
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

it('preserves unlisted disabled commands when toggling a listed command in either direction', async () => {
  let disabled = ['legacy']
  get.mockImplementation(() =>
    Promise.resolve({ data: { disabled }, response: new Response() }),
  )
  put.mockImplementation(
    (_path, options: { body: { disabled: Array<string> } }) => {
      disabled = options.body.disabled
      return Promise.resolve({ data: { disabled }, response: new Response() })
    },
  )
  const user = showCommands(true, disabled)
  const toggle = screen.getByRole<HTMLButtonElement>('switch', {
    name: '/notes',
    checked: true,
  })

  await user.click(toggle)
  await waitFor(() => expect(disabled).toEqual(['legacy', 'notes']))
  await waitFor(() => expect(toggle.disabled).toBe(false))
  await user.click(toggle)
  await waitFor(() => expect(disabled).toEqual(['legacy']))
})

it('optimistically disables a command and restores it after a failed update', async () => {
  let failRequest = (): void => {
    throw new Error('The update has not started')
  }
  put.mockImplementation(
    () =>
      new Promise<{ response: Response }>((resolve) => {
        failRequest = () =>
          resolve({ response: new Response(null, { status: 503 }) })
      }),
  )
  get.mockResolvedValue({
    data: { disabled: ['info'] },
    response: new Response(),
  })
  const user = showCommands()
  const toggle = screen.getByRole('switch', { name: '/notes', checked: true })

  await user.click(toggle)
  await waitFor(() => expect(toggle.getAttribute('aria-checked')).toBe('false'))
  expect(toggle.matches(':disabled')).toBe(true)
  expect(put).toHaveBeenCalledWith('/v1/chats/{chat_iid}/disabling', {
    params: { path: { chat_iid: 'chat' } },
    body: { disabled: ['info', 'notes'] },
  })

  failRequest()
  await waitFor(() => expect(toggle.getAttribute('aria-checked')).toBe('true'))
  expect(
    screen.getByRole('switch', { name: '/info', checked: false }),
  ).toBeTruthy()
})

it('shows read-only access and disables all update controls', () => {
  showCommands(false)
  expect(screen.getByText(/Read-only/)).toBeTruthy()
  expect(
    screen.getByRole('switch', { name: '/notes' }).matches(':disabled'),
  ).toBe(true)
  expect(
    screen.getByRole('button', { name: 'Disable all' }).matches(':disabled'),
  ).toBe(true)
  expect(
    screen.getByRole('button', { name: 'Enable all' }).matches(':disabled'),
  ).toBe(true)
})

it('confirms bulk changes to the full catalog even when the list is filtered', async () => {
  put.mockResolvedValue({
    data: { disabled: ['notes', 'info'] },
    response: new Response(),
  })
  get.mockResolvedValue({
    data: { disabled: ['notes', 'info'] },
    response: new Response(),
  })
  const user = showCommands()

  await user.type(
    screen.getByRole('searchbox', { name: 'Search commands' }),
    'notes',
  )
  expect(screen.queryByRole('switch', { name: '/info' })).toBeNull()
  await user.click(screen.getByRole('button', { name: 'Disable all' }))
  const dialog = await screen.findByRole('alertdialog', {
    name: 'Disable all commands?',
  })
  expect(put).not.toHaveBeenCalled()
  await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))
  expect(put).not.toHaveBeenCalled()
  await user.click(screen.getByRole('button', { name: 'Disable all' }))
  const confirm = await screen.findByRole('alertdialog', {
    name: 'Disable all commands?',
  })
  await user.click(within(confirm).getByRole('button', { name: 'Disable all' }))
  await waitFor(() =>
    expect(put).toHaveBeenCalledWith('/v1/chats/{chat_iid}/disabling', {
      params: { path: { chat_iid: 'chat' } },
      body: { disabled: ['notes', 'info'] },
    }),
  )
})
