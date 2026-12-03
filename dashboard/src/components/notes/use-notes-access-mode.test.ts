import { describe, expect, it } from 'vitest'
import { resolveNotesAccessMode } from './use-notes-access-mode'

describe('resolveNotesAccessMode', () => {
  it('prefers optimistic mode while a mutation is pending', () => {
    expect(resolveNotesAccessMode('hidden', true, [])).toBe('hidden')
  })

  it('returns dm when pm notes are enabled', () => {
    expect(resolveNotesAccessMode(null, true, [])).toBe('dm')
  })

  it('returns hidden when notes are disabled', () => {
    expect(resolveNotesAccessMode(null, false, ['notes'])).toBe('hidden')
  })

  it('falls back to group access otherwise', () => {
    expect(resolveNotesAccessMode(null, false, [])).toBe('group')
  })
})
