import { afterAll, afterEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, renderHook, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useNotesAccessMode } from './use-notes-access-mode'
import type { PropsWithChildren } from 'react'

const send = vi.hoisted(() => {
  const mockFetch = vi.fn<(request: Request) => Promise<Response>>()
  vi.stubGlobal('fetch', mockFetch)
  return mockFetch
})

vi.mock('@/lib/settings', () => ({
  settings: { apiBaseUrl: 'https://sophie.test/api' },
}))

afterEach(() => {
  cleanup()
  send.mockReset()
})

afterAll(() => vi.unstubAllGlobals())

function renderAccessMode() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return renderHook(() => useNotesAccessMode('test-chat'), {
    wrapper: ({ children }: PropsWithChildren) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    ),
  })
}

describe('useNotesAccessMode', () => {
  it('keeps the selection while saving and reconciles both queries after a partial failure', async () => {
    let pmEnabled = true
    let finishDisabledUpdate!: (response: Response) => void
    const disabledUpdate = new Promise<Response>((resolve) => {
      finishDisabledUpdate = resolve
    })
    send.mockImplementation(async (request) => {
      const isPmNotes = request.url.includes('/pmnotes/')
      if (request.method === 'GET') {
        return Response.json(
          isPmNotes ? { enabled: pmEnabled } : { disabled: ['notes', 'ping'] },
        )
      }
      if (request.method === 'PATCH') {
        expect(await request.json()).toEqual({ enabled: false })
        pmEnabled = false
        return Response.json({ enabled: pmEnabled })
      }
      expect(await request.json()).toEqual({ disabled: ['ping'] })
      return disabledUpdate
    })
    const { result } = renderAccessMode()
    await waitFor(() => expect(result.current.canChangeMode).toBe(true))
    expect(result.current.mode).toBe('dm')

    let change: Promise<void> | undefined
    act(() => {
      change = result.current.handleModeChange('group')
    })
    await waitFor(() =>
      expect(
        send.mock.calls.some(([request]) => request.method === 'PUT'),
      ).toBe(true),
    )
    expect(result.current.mode).toBe('group')
    expect(result.current.canChangeMode).toBe(false)
    await act(() => result.current.handleModeChange('hidden'))
    expect(result.current.mode).toBe('group')

    await act(async () => {
      finishDisabledUpdate(
        Response.json({ detail: 'Unavailable' }, { status: 503 }),
      )
      await change
    })

    expect(result.current.mode).toBe('hidden')
    expect(result.current.canChangeMode).toBe(true)
    const gets = send.mock.calls
      .map(([request]) => request)
      .filter((request) => request.method === 'GET')
    expect(
      gets.filter((request) => request.url.includes('/pmnotes/')),
    ).toHaveLength(2)
    expect(
      gets.filter((request) => request.url.includes('/disabling/')),
    ).toHaveLength(2)
  })

  it('keeps the current selection when the disabled commands query failed', async () => {
    send.mockImplementation((request) =>
      Promise.resolve(
        request.url.includes('/pmnotes/')
          ? Response.json({ enabled: false })
          : Response.json({ detail: 'Unavailable' }, { status: 503 }),
      ),
    )
    const { result } = renderAccessMode()
    await waitFor(() => expect(result.current.isLoading).toBe(false))

    await act(() => result.current.handleModeChange('hidden'))

    expect(result.current.mode).toBe('group')
    expect(result.current.canChangeMode).toBe(false)
    expect(send).toHaveBeenCalledTimes(2)
  })
})
