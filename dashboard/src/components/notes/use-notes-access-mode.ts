import { useMemo, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { $api } from '@/lib/api'
import { handleMutationError } from '@/lib/api-utils'
import { invalidateDisabledCommands } from '@/lib/disabling'
import { onMutationSuccess } from '@/lib/mutation-feedback'
import { invalidateNotesPmState } from '@/lib/notes'

export type NotesAccessMode = 'group' | 'dm' | 'hidden'

function resolveNotesAccessMode(
  optimisticMode: NotesAccessMode | null,
  pmNotesEnabled: boolean | undefined,
  disabledCommands: Array<string> | undefined,
): NotesAccessMode {
  if (optimisticMode) {
    return optimisticMode
  }

  if (pmNotesEnabled) {
    return 'dm'
  }

  if (disabledCommands?.includes('notes')) {
    return 'hidden'
  }

  return 'group'
}

export function useNotesAccessMode(chatIid: string) {
  const queryClient = useQueryClient()
  const [optimisticMode, setOptimisticMode] = useState<NotesAccessMode | null>(
    null,
  )

  const { data: pmNotesState, isLoading: isLoadingPm } = $api.useQuery(
    'get',
    '/notes/pmnotes/{chat_iid}',
    {
      params: { path: { chat_iid: chatIid } },
    },
  )

  const { data: disabledCmds, isLoading: isLoadingDisabled } = $api.useQuery(
    'get',
    '/disabling/disabled/{chat_iid}',
    {
      params: { path: { chat_iid: chatIid } },
    },
  )

  const updatePmNotes = $api.useMutation('patch', '/notes/pmnotes/{chat_iid}', {
    onSuccess: () => {
      setOptimisticMode(null)
    },
    onError: (error) =>
      handleMutationError(error, 'Failed to update notes settings'),
  })

  const updateDisabled = $api.useMutation(
    'put',
    '/disabling/disabled/{chat_iid}',
    {
      onSuccess: () => {
        setOptimisticMode(null)
      },
      onError: (error) =>
        handleMutationError(error, 'Failed to update notes settings'),
    },
  )

  const mode = useMemo(
    () =>
      resolveNotesAccessMode(
        optimisticMode,
        pmNotesState?.enabled,
        disabledCmds?.disabled,
      ),
    [disabledCmds?.disabled, optimisticMode, pmNotesState?.enabled],
  )

  const handleModeChange = async (newMode: string) => {
    const selectedMode = newMode as NotesAccessMode
    setOptimisticMode(selectedMode)

    if (!disabledCmds) {
      return
    }

    try {
      const nextDisabled = disabledCmds.disabled.includes('notes')
        ? disabledCmds.disabled.filter((command: string) => command !== 'notes')
        : disabledCmds.disabled

      if (selectedMode === 'group') {
        await updatePmNotes.mutateAsync({
          params: { path: { chat_iid: chatIid } },
          body: { enabled: false },
        })

        if (nextDisabled.length !== disabledCmds.disabled.length) {
          await updateDisabled.mutateAsync({
            params: { path: { chat_iid: chatIid } },
            body: { disabled: nextDisabled },
          })
        }
      }

      if (selectedMode === 'dm') {
        await updatePmNotes.mutateAsync({
          params: { path: { chat_iid: chatIid } },
          body: { enabled: true },
        })

        if (nextDisabled.length !== disabledCmds.disabled.length) {
          await updateDisabled.mutateAsync({
            params: { path: { chat_iid: chatIid } },
            body: { disabled: nextDisabled },
          })
        }
      }

      if (selectedMode === 'hidden') {
        await updatePmNotes.mutateAsync({
          params: { path: { chat_iid: chatIid } },
          body: { enabled: false },
        })

        if (!disabledCmds.disabled.includes('notes')) {
          await updateDisabled.mutateAsync({
            params: { path: { chat_iid: chatIid } },
            body: { disabled: [...disabledCmds.disabled, 'notes'] },
          })
        }
      }

      await Promise.all([
        invalidateNotesPmState(queryClient, chatIid),
        invalidateDisabledCommands(queryClient, chatIid),
      ])

      onMutationSuccess('Notes settings updated')()
    } catch (error) {
      console.error('Failed to update notes settings', error)
      setOptimisticMode(null)
    }
  }

  return { mode, isLoading: isLoadingPm || isLoadingDisabled, handleModeChange }
}

export { resolveNotesAccessMode }
