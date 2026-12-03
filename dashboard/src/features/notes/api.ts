import {
  queryOptions,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'
import { toast } from 'sonner'
import { t } from 'ttag'
import type { components } from '@/lib/api-schema'
import { api } from '@/shared/api/client'
import {
  ApiError,
  getApiErrorMessage,
  isApiErrorStatus,
} from '@/shared/api/errors'

type EditableNoteFields =
  | 'names'
  | 'text'
  | 'parse_mode'
  | 'buttons'
  | 'description'
  | 'ai_description'
  | 'note_group'
  | 'preview'
export type NoteCreate = Pick<
  components['schemas']['NoteCreate'],
  EditableNoteFields
>
export type NoteUpdate = Pick<
  components['schemas']['NoteUpdate'],
  EditableNoteFields
>

const notesPath = '/v1/chats/{chat_iid}/notes'
const notePath = '/v1/chats/{chat_iid}/notes/{note_id}'
const settingsPath = '/v1/chats/{chat_iid}/notes/settings'

export const noteKeys = {
  list: (chatIid: string) => ['notes', chatIid, 'list'] as const,
  detail: (chatIid: string, noteId: string) =>
    ['notes', chatIid, 'detail', noteId] as const,
  settings: (chatIid: string) => ['notes', chatIid, 'settings'] as const,
}

export function notesQueryOptions(chatIid: string) {
  return queryOptions({
    queryKey: noteKeys.list(chatIid),
    queryFn: async ({ signal }) => {
      const { data, response, error } = await api.GET(notesPath, {
        params: { path: { chat_iid: chatIid } },
        signal,
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
  })
}

export function noteQueryOptions(chatIid: string, noteId: string) {
  return queryOptions({
    queryKey: noteKeys.detail(chatIid, noteId),
    queryFn: async ({ signal }) => {
      const { data, response, error } = await api.GET(notePath, {
        params: { path: { chat_iid: chatIid, note_id: noteId } },
        signal,
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
    retry: (failureCount, error) =>
      !isApiErrorStatus(error, 404) && failureCount < 2,
  })
}

export function noteSettingsQueryOptions(chatIid: string) {
  return queryOptions({
    queryKey: noteKeys.settings(chatIid),
    queryFn: async ({ signal }) => {
      const { data, response, error } = await api.GET(settingsPath, {
        params: { path: { chat_iid: chatIid } },
        signal,
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
  })
}

export function useCreateNoteMutation(chatIid: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (body: NoteCreate) => {
      const { data, response, error } = await api.POST(notesPath, {
        params: { path: { chat_iid: chatIid } },
        body,
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: noteKeys.list(chatIid) })
      toast.success(t`Note created.`)
    },
    onError: (error) =>
      toast.error(getApiErrorMessage(error, t`Could not create the note.`)),
  })
}

export function useUpdateNoteMutation(chatIid: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({
      noteId,
      body,
    }: {
      noteId: string
      body: NoteUpdate
    }) => {
      const { data, response, error } = await api.PATCH(notePath, {
        params: { path: { chat_iid: chatIid, note_id: noteId } },
        body,
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
    onSuccess: async (note, { noteId }) => {
      const { queryKey } = noteQueryOptions(chatIid, noteId)
      await queryClient.cancelQueries({ queryKey })
      queryClient.setQueryData(queryKey, (previous) => ({
        ...note,
        resolved_media: { ...previous?.resolved_media, ...note.resolved_media },
      }))
      void queryClient.invalidateQueries({ queryKey })
      void queryClient.invalidateQueries({ queryKey: noteKeys.list(chatIid) })
      toast.success(t`Note saved.`)
    },
    onError: (error) =>
      toast.error(getApiErrorMessage(error, t`Could not save the note.`)),
  })
}

export function useDeleteNoteMutation(chatIid: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (noteId: string) => {
      const { response, error } = await api.DELETE(notePath, {
        params: { path: { chat_iid: chatIid, note_id: noteId } },
      })
      if (!response.ok) throw new ApiError(response.status, error)
    },
    onSuccess: async (_, noteId) => {
      const detailKey = noteKeys.detail(chatIid, noteId)
      const listKey = notesQueryOptions(chatIid).queryKey
      await Promise.all([
        queryClient.cancelQueries({ queryKey: detailKey }),
        queryClient.cancelQueries({ queryKey: listKey }),
      ])
      queryClient.removeQueries({ queryKey: detailKey })
      queryClient.setQueryData(
        listKey,
        (previous) =>
          previous && {
            ...previous,
            notes: previous.notes.filter((note) => note.id !== noteId),
          },
      )
      void queryClient.invalidateQueries({ queryKey: listKey })
      toast.success(t`Note deleted.`)
    },
    onError: (error) =>
      toast.error(getApiErrorMessage(error, t`Could not delete the note.`)),
  })
}

export function useUpdateNoteSettingsMutation(chatIid: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (enabled: boolean) => {
      const { data, response, error } = await api.PATCH(settingsPath, {
        params: { path: { chat_iid: chatIid } },
        body: { enabled },
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
    onSuccess: async (settings) => {
      const { queryKey } = noteSettingsQueryOptions(chatIid)
      await queryClient.cancelQueries({ queryKey })
      queryClient.setQueryData(queryKey, settings)
      toast.success(t`Note settings saved.`)
    },
    onError: (error) =>
      toast.error(getApiErrorMessage(error, t`Could not save note settings.`)),
  })
}
