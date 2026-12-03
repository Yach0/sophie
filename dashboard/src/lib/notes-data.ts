import { useQueryClient } from '@tanstack/react-query'
import { $api } from './api'
import { noteDetailQueryOptions, noteListQueryOptions } from './notes'
import { useGroup } from './group-context'

export function useNotesList() {
  const { selectedGroupId } = useGroup()

  const query = $api.useQuery(
    'get',
    '/notes/{chat_iid}',
    {
      params: { path: { chat_iid: selectedGroupId ?? '' } },
    },
    {
      enabled: !!selectedGroupId,
    },
  )

  return { ...query, selectedGroupId }
}

export function useNoteDetail(noteId: string) {
  const { selectedGroupId } = useGroup()

  const query = $api.useQuery(
    'get',
    '/notes/{chat_iid}/{note_id}',
    {
      params: { path: { chat_iid: selectedGroupId ?? '', note_id: noteId } },
    },
    {
      enabled: !!selectedGroupId,
    },
  )

  return { ...query, selectedGroupId }
}

export function usePrefetchNote() {
  const queryClient = useQueryClient()

  return (chatId: string, noteId: string) =>
    queryClient.prefetchQuery(noteDetailQueryOptions(chatId, noteId))
}

export { noteListQueryOptions }
