import { useCallback } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { createNotePayload } from './note-editor-state'
import { useNoteEditorState } from './use-note-editor-state'
import type { NoteWithResolvedMedia } from '@/lib/telegram-media'
import { $api } from '@/lib/api'
import { handleMutationError } from '@/lib/api-utils'
import {
  editorButtonsToApi,
  htmlToTelegram,
} from '@/components/telegram-editor'
import { invalidateNoteDetail, invalidateNotesList } from '@/lib/notes'
import { onMutationSuccess } from '@/lib/mutation-feedback'

interface UseNoteEditorOptions {
  noteId?: string | null
  chatId: string | null
  initialNote?: NoteWithResolvedMedia
  onSuccess?: () => void
  readOnly?: boolean
}

export function useNoteEditor({
  noteId,
  chatId,
  initialNote,
  onSuccess,
  readOnly,
}: UseNoteEditorOptions) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const isNew = !noteId
  const { formState, html, buttons, setHtml, setButtons, patchFormState } =
    useNoteEditorState(initialNote, isNew)
  const getTelegramHTML = useCallback(() => htmlToTelegram(html), [html])

  const createMutation = $api.useMutation('post', '/notes/{chat_iid}', {
    onSuccess: onMutationSuccess('Note created successfully', () => {
      if (chatId) {
        void invalidateNotesList(queryClient, chatId)
      }
      if (onSuccess) {
        onSuccess()
      } else {
        void navigate({ to: '/notes' })
      }
    }),
    onError: (error) => handleMutationError(error, 'Failed to create note'),
  })

  const updateMutation = $api.useMutation(
    'patch',
    '/notes/{chat_iid}/{note_id}',
    {
      onSuccess: onMutationSuccess('Note updated successfully', () => {
        if (chatId) {
          void invalidateNotesList(queryClient, chatId)
        }
        if (chatId && noteId) {
          void invalidateNoteDetail(queryClient, chatId, noteId)
        }
        onSuccess?.()
      }),
      onError: (error) => handleMutationError(error, 'Failed to update note'),
    },
  )

  const deleteMutation = $api.useMutation(
    'delete',
    '/notes/{chat_iid}/{note_id}',
    {
      onSuccess: onMutationSuccess('Note deleted successfully', () => {
        if (chatId) {
          void invalidateNotesList(queryClient, chatId)
        }
        void navigate({ to: '/notes' })
      }),
      onError: (error) => handleMutationError(error, 'Failed to delete note'),
    },
  )

  const handleSave = useCallback(() => {
    if (readOnly) return
    if (!chatId) return

    const payload = createNotePayload(
      formState,
      getTelegramHTML(),
      editorButtonsToApi(buttons),
    )

    if (isNew) {
      createMutation.mutate({
        params: { path: { chat_iid: chatId } },
        body: payload,
      })
    } else {
      updateMutation.mutate({
        params: { path: { chat_iid: chatId, note_id: noteId } },
        body: payload,
      })
    }
  }, [
    readOnly,
    chatId,
    isNew,
    noteId,
    formState,
    getTelegramHTML,
    buttons,
    createMutation,
    updateMutation,
  ])

  const handleDelete = useCallback(() => {
    if (readOnly) return
    if (!chatId || !noteId) return
    if (confirm('Are you sure you want to delete this note?')) {
      deleteMutation.mutate({
        params: { path: { chat_iid: chatId, note_id: noteId } },
      })
    }
  }, [readOnly, chatId, noteId, deleteMutation])

  return {
    formState,
    patchFormState,
    html,
    setHtml,
    buttons,
    setButtons,
    getTelegramHTML,
    handleSave,
    handleDelete,
    isLoading: false,
    isSaving: createMutation.isPending || updateMutation.isPending,
    isDeleting: deleteMutation.isPending,
    note: initialNote,
  }
}
