import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { LogsPanel } from './logs-panel'

const get = vi.hoisted(() => vi.fn())
vi.mock('@/shared/api/client', () => ({ api: { GET: get } }))

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
})

it('queries the current page and uses server pagination for navigation', async () => {
  get.mockResolvedValue({
    data: {
      items: [
        {
          id: 'one',
          event: 'user_unmuted',
          event_display: 'User unmuted',
          user_id: 7,
          user_name: 'Alex',
          timestamp: '2026-01-02T03:04:05Z',
          details: { reason: 'Mute expired' },
        },
      ],
      total: 26,
      limit: 25,
      offset: 25,
      has_more: false,
    },
    response: new Response(),
  })
  const client = new QueryClient()
  const onPageChange = vi.fn()
  const user = userEvent.setup()
  render(
    <QueryClientProvider client={client}>
      <LogsPanel
        chatIid="chat"
        page={2}
        limit={25}
        onPageChange={onPageChange}
      />
    </QueryClientProvider>,
  )
  expect(await screen.findByText('Showing 26–26 of 26')).toBeTruthy()
  expect(get).toHaveBeenCalledWith(
    '/v1/chats/{chat_iid}/logs',
    expect.objectContaining({
      params: { path: { chat_iid: 'chat' }, query: { limit: 25, offset: 25 } },
    }),
  )
  expect(
    screen.getByRole('button', { name: 'Next' }).matches(':disabled'),
  ).toBe(true)
  expect(screen.getByText('Alex · ID 7')).toBeTruthy()
  await user.click(screen.getByText('Event details'))
  expect(screen.getByText(/Mute expired/).closest('details')?.open).toBe(true)

  await user.click(screen.getByRole('button', { name: 'Previous' }))
  expect(onPageChange).toHaveBeenCalledWith(1)
})
