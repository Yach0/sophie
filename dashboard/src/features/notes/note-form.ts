import { t } from 'ttag'
import { z } from 'zod'
import {
  apiButtonsToEditor,
  editorButtonsToApi,
  htmlToTelegram,
  telegramToHtml,
} from '@/components/telegram-editor'
import type { MessageButton } from '@/components/telegram-editor'
import type { NoteResponse } from '@/lib/telegram-media'
import type { NoteCreate, NoteUpdate } from './api'

function splitNoteNames(value: string): Array<string> {
  return value.split(/[\s,]+/).filter(Boolean)
}

function noteNamesSchema() {
  const maxLength = 64
  const name = z
    .string()
    .max(maxLength, t`Each note name must be ${maxLength} characters or fewer.`)
    .regex(
      /^[a-zA-Z0-9_-]+$/,
      t`Use only letters A–Z, numbers, underscores, and hyphens in note names.`,
    )
  return z
    .array(name)
    .min(1, t`Enter at least one note name.`)
    .refine(
      (names) =>
        new Set(names.map((entry) => entry.toLowerCase())).size ===
        names.length,
      t`Each note name must be different.`,
    )
}

export function validateNoteNames(value: string): string | undefined {
  const result = noteNamesSchema().safeParse(splitNoteNames(value))
  return result.error?.issues[0]?.message
}

function normalizeNoteNames(value: string): Array<string> {
  return splitNoteNames(value).map((name) => name.toLowerCase())
}

export interface NoteDraft {
  names: string
  html: string
  buttons: Array<MessageButton>
  description: string
  aiDescription: boolean
  noteGroup: string
  preview: boolean
}

export function createNoteDraft(note?: NoteResponse): NoteDraft {
  const text = note?.text ?? ''
  const html =
    note?.parse_mode === 'md'
      ? text
          .replaceAll('&', '&amp;')
          .replaceAll('<', '&lt;')
          .replaceAll('>', '&gt;')
      : text
  return {
    names: note?.names.join(', ') ?? '',
    html: telegramToHtml(html),
    buttons: apiButtonsToEditor(note?.buttons ?? []),
    description: note?.description ?? '',
    aiDescription: note?.ai_description ?? false,
    noteGroup: note?.note_group ?? '',
    preview: note?.preview ?? false,
  }
}

export function createNoteBody(draft: NoteDraft): NoteCreate {
  return {
    names: normalizeNoteNames(draft.names),
    text: htmlToTelegram(draft.html),
    parse_mode: 'html',
    buttons: editorButtonsToApi(draft.buttons),
    description: draft.description || null,
    ai_description: draft.aiDescription,
    note_group: draft.noteGroup || null,
    preview: draft.preview,
  }
}

export function updateNoteBody(
  draft: NoteDraft,
  initial: NoteDraft,
): NoteUpdate {
  const patch: NoteUpdate = {}
  if (draft.names !== initial.names)
    patch.names = normalizeNoteNames(draft.names)
  if (draft.html !== initial.html) {
    patch.text = htmlToTelegram(draft.html)
    patch.parse_mode = 'html'
  }
  if (
    draft.buttons.length !== initial.buttons.length ||
    draft.buttons.some((button, index) => {
      const previous = initial.buttons[index]
      return (
        !previous ||
        button.text !== previous.text ||
        button.type !== previous.type ||
        button.value !== previous.value ||
        button.isSameRow !== previous.isSameRow ||
        button.style !== previous.style
      )
    })
  ) {
    patch.buttons = editorButtonsToApi(draft.buttons)
  }
  if (draft.description !== initial.description)
    patch.description = draft.description || null
  if (draft.aiDescription !== initial.aiDescription)
    patch.ai_description = draft.aiDescription
  if (draft.noteGroup !== initial.noteGroup)
    patch.note_group = draft.noteGroup || null
  if (draft.preview !== initial.preview) patch.preview = draft.preview
  return patch
}
