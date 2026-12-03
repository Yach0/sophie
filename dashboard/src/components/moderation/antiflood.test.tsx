import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Antiflood } from './antiflood'

vi.mock('@/lib/group-context', () => ({
  useGroup: () => ({ selectedGroupId: 'test-chat', isLoading: false }),
}))
vi.mock('@/lib/settings', () => ({
  settings: { apiBaseUrl: 'https://sophie.test/api' },
}))

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function renderAntiflood() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <Antiflood />
    </QueryClientProvider>,
  )
}

describe('Antiflood settings', () => {
  it('loads the selected group and saves the values without replacing its action', async () => {
    const actions = [{ name: 'mute_user', data: { duration: 600 } }]
    const current = {
      chat_iid: 'test-chat',
      chat_tid: -10012345,
      enabled: false,
      message_count: 7,
      actions,
    }
    const send = vi.fn(async (request: Request) => {
      expect(new URL(request.url).pathname).toBe('/api/antiflood/test-chat')
      if (request.method === 'GET') return Response.json(current)

      expect(request.method).toBe('PUT')
      const body: unknown = await request.json()
      expect(body).toEqual({ enabled: true, message_count: 9, actions })
      return Response.json({ ...current, enabled: true, message_count: 9 })
    })
    vi.stubGlobal('fetch', send)

    renderAntiflood()
    const user = userEvent.setup()
    const threshold = await screen.findByRole('spinbutton', {
      name: 'Message threshold',
    })
    const enabled = screen.getByRole('switch', { name: 'Enable Antiflood' })
    const save = screen.getByRole('button', { name: 'Save settings' })
    expect(threshold).toHaveProperty('value', '7')
    expect(enabled.getAttribute('aria-checked')).toBe('false')
    expect(save).toHaveProperty('disabled', true)

    await user.click(enabled)
    await user.clear(threshold)
    await user.type(threshold, '9')
    await user.click(save)

    await waitFor(() => {
      expect(save.textContent).toBe('Save settings')
      expect(save).toHaveProperty('disabled', true)
    })
    expect(send).toHaveBeenCalledTimes(2)
    expect(enabled.getAttribute('aria-checked')).toBe('true')
    expect(threshold).toHaveProperty('value', '9')
  })

  it('does not present editable defaults if loading the settings fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          Response.json({ detail: 'Forbidden' }, { status: 403 }),
        ),
    )

    renderAntiflood()

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Could not load antiflood settings.',
    )
    expect(screen.queryByRole('switch')).toBeNull()
  })
})
