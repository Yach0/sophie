import { useCallback, useEffect, useReducer } from 'react'
import { createInitialNoteFormState } from './note-editor-state'
import type { MessageButton } from '@/components/telegram-editor/types'
import type { NoteFormState } from './note-editor-state'
import type { NoteWithResolvedMedia } from '@/lib/telegram-media'
import { apiButtonsToEditor } from '@/components/telegram-editor'
import { updateWithPatch } from '@/lib/api-utils'

interface NoteEditorState {
  formState: NoteFormState
  html: string
  buttons: Array<MessageButton>
}

type NoteEditorAction =
  | { type: 'hydrate'; note: NoteWithResolvedMedia | undefined; isNew: boolean }
  | { type: 'set-html'; html: string }
  | { type: 'set-buttons'; buttons: Array<MessageButton> }
  | { type: 'patch-form'; patch: NoteFormState }

function createNoteEditorState(
  note: NoteWithResolvedMedia | undefined,
  isNew: boolean,
): NoteEditorState {
  return {
    formState: createInitialNoteFormState(note, isNew),
    html: note?.text || '',
    buttons: apiButtonsToEditor(note?.buttons || []),
  }
}

function noteEditorReducer(
  state: NoteEditorState,
  action: NoteEditorAction,
): NoteEditorState {
  switch (action.type) {
    case 'hydrate':
      return createNoteEditorState(action.note, action.isNew)
    case 'set-html':
      return { ...state, html: action.html }
    case 'set-buttons':
      return { ...state, buttons: action.buttons }
    case 'patch-form':
      return {
        ...state,
        formState: updateWithPatch(state.formState, action.patch),
      }
  }
}

export function useNoteEditorState(
  note: NoteWithResolvedMedia | undefined,
  isNew: boolean,
) {
  const [state, dispatch] = useReducer(
    noteEditorReducer,
    createNoteEditorState(note, isNew),
  )

  useEffect(() => {
    dispatch({ type: 'hydrate', note, isNew })
  }, [isNew, note])

  const setHtml = useCallback((html: string) => {
    dispatch({ type: 'set-html', html })
  }, [])

  const setButtons = useCallback((buttons: Array<MessageButton>) => {
    dispatch({ type: 'set-buttons', buttons })
  }, [])

  const patchFormState = useCallback((patch: NoteFormState) => {
    dispatch({ type: 'patch-form', patch })
  }, [])

  return {
    ...state,
    setHtml,
    setButtons,
    patchFormState,
  }
}
