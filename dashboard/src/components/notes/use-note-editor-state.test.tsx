import { renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { useNoteEditorState } from './use-note-editor-state'
import { ensureDom } from '@/components/telegram-editor/__tests__/test-dom'

ensureDom()

describe('useNoteEditorState', () => {
  it('rehydrates editor state when the active note changes', () => {
    const firstNote = {
      text: '<p>First</p>',
      buttons: [[{ text: 'One', action: 'url', data: 'https://a' }]],
      names: ['first'],
      preview: false,
      description: 'First note',
    } as never

    const secondNote = {
      text: '<p>Second</p>',
      buttons: [[{ text: 'Two', action: 'url', data: 'https://b' }]],
      names: ['second'],
      preview: true,
      description: 'Second note',
    } as never

    const hook = renderHook(({ note }) => useNoteEditorState(note, false), {
      initialProps: { note: firstNote },
    })

    expect(hook.result.current.html).toBe('<p>First</p>')
    expect(hook.result.current.formState.names).toEqual(['first'])
    expect(hook.result.current.buttons[0]?.text).toBe('One')

    hook.result.current.setHtml('<p>Edited</p>')

    hook.rerender({ note: secondNote })

    expect(hook.result.current.html).toBe('<p>Second</p>')
    expect(hook.result.current.formState.names).toEqual(['second'])
    expect(hook.result.current.formState.preview).toBe(true)
    expect(hook.result.current.buttons[0]?.text).toBe('Two')
  })
})
