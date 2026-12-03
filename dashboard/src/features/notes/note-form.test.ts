import { describe, expect, it } from 'vitest'
import {
  createNoteBody,
  createNoteDraft,
  updateNoteBody,
  validateNoteNames,
} from './note-form'

describe('note names', () => {
  it('accepts comma- and space-separated names and normalizes their case', () => {
    const names = ' Welcome, Help_1   FAQ-2 '
    expect(validateNoteNames(names)).toBeUndefined()
    expect(createNoteBody({ ...createNoteDraft(), names }).names).toEqual([
      'welcome',
      'help_1',
      'faq-2',
    ])
  })

  it('rejects empty, invalid, long, and duplicate names', () => {
    expect(validateNoteNames(' ,  ')).toBe('Enter at least one note name.')
    expect(validateNoteNames('valid, bad!')).toContain('Use only letters')
    expect(validateNoteNames('valid, ' + 'x'.repeat(65))).toContain(
      '64 characters',
    )
    expect(validateNoteNames('Welcome welcome')).toBe(
      'Each note name must be different.',
    )
  })
})

it('only patches changed fields when editing a note', () => {
  const initial = {
    ...createNoteDraft(),
    names: 'welcome',
    html: '<p>Hello</p>',
  }
  expect(
    updateNoteBody(
      { ...initial, noteGroup: 'onboarding', aiDescription: true },
      initial,
    ),
  ).toEqual({
    note_group: 'onboarding',
    ai_description: true,
  })
  expect(
    updateNoteBody({ ...initial, html: '<p>Updated</p>' }, initial),
  ).toEqual({
    text: 'Updated',
    parse_mode: 'html',
  })
})
