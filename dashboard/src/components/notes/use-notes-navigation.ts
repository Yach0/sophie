import { useNavigate } from '@tanstack/react-router'
import { useQueryClient } from '@tanstack/react-query'
import type { NoteResponse } from '@/lib/telegram-media'
import { noteDetailQueryOptions } from '@/lib/notes'

export function useNotesNavigation(selectedChatId: string | null) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const handleStartEdit = async (note: NoteResponse) => {
    if (selectedChatId) {
      // Prefetch to show spinner in the list before navigating
      try {
        await queryClient.prefetchQuery(
          noteDetailQueryOptions(selectedChatId, note.id!),
        )
      } catch {
        // Navigate even if prefetch fails.
      }
    }
    await navigate({
      to: '/notes/$noteId',
      params: { noteId: note.id! },
    })
  }

  const handleStartCreate = () => {
    void navigate({ to: '/notes/create' })
  }

  return {
    handleStartEdit,
    handleStartCreate,
  }
}
