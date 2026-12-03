import { useMemo, useRef, useState } from 'react'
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
  const saving = useRef(false)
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

  const updatePmNotes = $api.useMutation('patch', '/notes/pmnotes/{chat_iid}')
  const updateDisabled = $api.useMutation(
    'put',
    '/disabling/disabled/{chat_iid}',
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
    if (
      !disabledCmds ||
      saving.current ||
      (newMode !== 'group' && newMode !== 'dm' && newMode !== 'hidden')
    ) {
      return
    }

    saving.current = true
    setOptimisticMode(newMode)
    const disabled = disabledCmds.disabled
    const shouldDisableNotes = newMode === 'hidden'

    try {
      try {
        await updatePmNotes.mutateAsync({
          params: { path: { chat_iid: chatIid } },
          body: { enabled: newMode === 'dm' },
        })

        if (disabled.includes('notes') !== shouldDisableNotes) {
          await updateDisabled.mutateAsync({
            params: { path: { chat_iid: chatIid } },
            body: {
              disabled: shouldDisableNotes
                ? [...disabled, 'notes']
                : disabled.filter((command) => command !== 'notes'),
            },
          })
        }
      } finally {
        await Promise.all([
          invalidateNotesPmState(queryClient, chatIid),
          invalidateDisabledCommands(queryClient, chatIid),
        ])
      }
      onMutationSuccess('Notes settings updated')()
    } catch (error) {
      handleMutationError(error, 'Failed to update notes settings')
    } finally {
      saving.current = false
      setOptimisticMode(null)
    }
  }

  return {
    mode,
    isLoading: isLoadingPm || isLoadingDisabled,
    canChangeMode: Boolean(disabledCmds) && optimisticMode === null,
    handleModeChange,
  }
}

export { resolveNotesAccessMode }
