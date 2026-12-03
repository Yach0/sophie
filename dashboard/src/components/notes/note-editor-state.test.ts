import { describe, expect, it } from 'vitest'
import {
  createInitialNoteFormState,
  createNotePayload,
} from './note-editor-state'

describe('createInitialNoteFormState', () => {
  it('builds defaults for a new note', () => {
    expect(createInitialNoteFormState(undefined, true)).toEqual({
      names: ['new_note'],
      text: '',
      buttons: [],
      preview: false,
      description: '',
      parse_mode: 'html',
    })
  })

  it('hydrates from an existing note', () => {
    expect(
      createInitialNoteFormState(
        {
          names: ['hello'],
          text: '<p>hi</p>',
          buttons: [],
          preview: true,
          description: 'desc',
        } as never,
        false,
      ),
    ).toEqual({
      names: ['hello'],
      text: '<p>hi</p>',
      buttons: [],
      preview: true,
      description: 'desc',
      parse_mode: 'html',
    })
  })
})

describe('createNotePayload', () => {
  it('trims empty note names and keeps note settings', () => {
    expect(
      createNotePayload(
        {
          names: [' hello ', '   '],
          preview: true,
          description: 'test',
          note_group: 'general',
        },
        '<p>body</p>',
        [] as never,
      ),
    ).toEqual({
      names: ['hello'],
      text: '<p>body</p>',
      buttons: [],
      parse_mode: 'html',
      preview: true,
      ai_description: false,
      description: 'test',
      note_group: 'general',
    })
  })
})
