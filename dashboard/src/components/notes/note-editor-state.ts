import type { Writable } from 'openapi-typescript-helpers'
import type { components } from '@/lib/api-schema'
import type { NoteWithResolvedMedia } from '@/lib/telegram-media'
import type { editorButtonsToApi } from '@/components/telegram-editor'

type NoteCreate = Writable<components['schemas']['NoteCreate']>

export type NoteFormState = Partial<
  Pick<
    NoteCreate,
    | 'names'
    | 'text'
    | 'buttons'
    | 'preview'
    | 'description'
    | 'parse_mode'
    | 'note_group'
  >
>

export function createInitialNoteFormState(
  note: NoteWithResolvedMedia | undefined,
  isNew: boolean,
): NoteFormState {
  if (!note) {
    return {
      names: isNew ? ['new_note'] : [],
      text: '',
      buttons: [],
      preview: false,
      description: '',
      parse_mode: 'html',
    }
  }

  return {
    names: note.names,
    text: note.text,
    buttons: note.buttons,
    preview: note.preview || false,
    description: note.description,
    parse_mode: 'html',
  }
}

const NOTE_NAME_MAX_LENGTH = 64
const NOTE_NAME_PATTERN = /^[a-zA-Z0-9_-]+$/

export function validateNoteName(name: string): string | null {
  if (name.length === 0) return 'Note name cannot be empty'
  if (name.length > NOTE_NAME_MAX_LENGTH)
    return `Note name must be ${NOTE_NAME_MAX_LENGTH} characters or less`
  if (!NOTE_NAME_PATTERN.test(name))
    return 'Note name can only contain letters, numbers, underscores, and hyphens'
  return null
}

export function sanitizeNoteNames(names: Array<string>): Array<string> {
  return names
    .map((name) => name.trim().toLowerCase().slice(0, NOTE_NAME_MAX_LENGTH))
    .filter(Boolean)
    .filter((name) => NOTE_NAME_PATTERN.test(name))
}

export function createNotePayload(
  formState: NoteFormState,
  html: string,
  buttons: ReturnType<typeof editorButtonsToApi>,
): NoteCreate {
  return {
    names: sanitizeNoteNames(formState.names || []),
    text: html,
    buttons: buttons,
    parse_mode: 'html',
    preview: formState.preview || false,
    ai_description: false,
    description: formState.description || '',
    note_group: formState.note_group,
  }
}
