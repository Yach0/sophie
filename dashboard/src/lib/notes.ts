import { $api } from './api'
import { getStoredSelectedGroupId } from './groups'
import type { QueryClient } from '@tanstack/react-query'

export function noteListQueryOptions(chatId: string) {
  return $api.queryOptions('get', '/notes/{chat_iid}', {
    params: { path: { chat_iid: chatId } },
  })
}

export function noteDetailQueryOptions(chatId: string, noteId: string) {
  return $api.queryOptions('get', '/notes/{chat_iid}/{note_id}', {
    params: { path: { chat_iid: chatId, note_id: noteId } },
  })
}

export function notesPmStateQueryOptions(chatId: string) {
  return $api.queryOptions('get', '/notes/pmnotes/{chat_iid}', {
    params: { path: { chat_iid: chatId } },
  })
}

export function invalidateNotesPmState(
  queryClient: QueryClient,
  chatId: string,
) {
  return queryClient.invalidateQueries({
    queryKey: notesPmStateQueryOptions(chatId).queryKey,
  })
}

export function prefetchStoredGroupNotes(queryClient: QueryClient) {
  const chatId = getStoredSelectedGroupId()
  if (!chatId) {
    return
  }

  void queryClient.ensureQueryData(noteListQueryOptions(chatId))
}

export function prefetchStoredGroupNote(
  queryClient: QueryClient,
  noteId: string,
) {
  const chatId = getStoredSelectedGroupId()
  if (!chatId) {
    return
  }

  void queryClient.ensureQueryData(noteDetailQueryOptions(chatId, noteId))
}

export function invalidateNotesList(queryClient: QueryClient, chatId: string) {
  return queryClient.invalidateQueries({
    queryKey: noteListQueryOptions(chatId).queryKey,
  })
}

export function invalidateNoteDetail(
  queryClient: QueryClient,
  chatId: string,
  noteId: string,
) {
  return queryClient.invalidateQueries({
    queryKey: noteDetailQueryOptions(chatId, noteId).queryKey,
  })
}
