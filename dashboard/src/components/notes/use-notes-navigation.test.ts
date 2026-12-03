import { renderHook } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ensureDom } from '@/components/telegram-editor/__tests__/test-dom'

ensureDom()

const mockNavigate = vi.fn()
const mockQueryOptions = vi.fn()
const useQueryClientMock = vi.fn()
const mockApi = {
  use: vi.fn(),
  GET: vi.fn(),
  POST: vi.fn(),
}
const mockSetAuthToken = vi.fn()
const mockRefreshToken = vi.fn()

vi.mock('@tanstack/react-router', () => ({
  useNavigate: () => mockNavigate,
}))

vi.mock('@/lib/api', () => ({
  api: mockApi,
  $api: {
    queryOptions: (...args: Array<unknown>) => mockQueryOptions(...args),
  },
  setAuthToken: (...args: Array<unknown>) => mockSetAuthToken(...args),
  refreshToken: (...args: Array<unknown>) => mockRefreshToken(...args),
}))

vi.mock('@tanstack/react-query', () => ({
  useQuery: vi.fn(),
  useQueryClient: () => useQueryClientMock(),
}))

describe('useNotesNavigation', () => {
  const note = { id: 'note123', title: 'Test Note' }
  let mockQueryClient: { prefetchQuery: ReturnType<typeof vi.fn> }

  beforeEach(() => {
    mockQueryClient = {
      prefetchQuery: vi.fn().mockResolvedValue(undefined),
    }

    useQueryClientMock.mockReturnValue(mockQueryClient)
    mockNavigate.mockReset()
    mockQueryOptions.mockReset()
    mockQueryOptions.mockReturnValue({ queryKey: ['test-query'] })
  })

  it('should handle start create navigation', async () => {
    const { useNotesNavigation } = await import('./use-notes-navigation')

    const { result } = renderHook(() => useNotesNavigation('chat123'))

    result.current.handleStartCreate()

    expect(mockNavigate).toHaveBeenCalledWith({
      to: '/notes/create',
    })
  })

  it('should handle start edit navigation without selected chat', async () => {
    const { useNotesNavigation } = await import('./use-notes-navigation')

    const { result } = renderHook(() => useNotesNavigation(null))

    await result.current.handleStartEdit(note as any)

    expect(mockQueryClient.prefetchQuery).not.toHaveBeenCalled()
    expect(mockNavigate).toHaveBeenCalledWith({
      to: '/notes/$noteId',
      params: { noteId: note.id },
    })
  })

  it('should prefetch note data when selected chat is provided', async () => {
    const { useNotesNavigation } = await import('./use-notes-navigation')

    const { result } = renderHook(() => useNotesNavigation('chat123'))

    await result.current.handleStartEdit(note as any)

    expect(mockQueryOptions).toHaveBeenCalledWith(
      'get',
      '/notes/{chat_iid}/{note_id}',
      {
        params: { path: { chat_iid: 'chat123', note_id: note.id } },
      },
    )
    expect(mockQueryClient.prefetchQuery).toHaveBeenCalledWith({
      queryKey: ['test-query'],
    })
    expect(mockNavigate).toHaveBeenCalledWith({
      to: '/notes/$noteId',
      params: { noteId: note.id },
    })
  })

  it('should navigate to edit page regardless of prefetch success', async () => {
    const { useNotesNavigation } = await import('./use-notes-navigation')
    mockQueryClient.prefetchQuery.mockRejectedValueOnce(
      new Error('prefetch failed'),
    )

    const { result } = renderHook(() => useNotesNavigation('chat123'))

    await expect(
      result.current.handleStartEdit(note as any),
    ).resolves.toBeUndefined()

    expect(mockNavigate).toHaveBeenCalledWith({
      to: '/notes/$noteId',
      params: { noteId: note.id },
    })
  })
})
