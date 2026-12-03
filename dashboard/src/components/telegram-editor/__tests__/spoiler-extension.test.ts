import { Editor } from '@tiptap/core'
import StarterKit from '@tiptap/starter-kit'
import { describe, expect, it, onTestFinished } from 'vitest'

import { Spoiler } from '../spoiler-extension'
import { ensureDom } from './test-dom'

// Set up DOM before importing TipTap
ensureDom()

function createSpoilerEditor(content = '<p>Secret</p>') {
  ensureDom()
  return new Editor({
    extensions: [StarterKit, Spoiler],
    content,
  })
}

describe('Spoiler extension commands', () => {
  it('toggles spoiler mark across selection', () => {
    const editor = createSpoilerEditor()
    onTestFinished(() => editor.destroy())

    editor.commands.selectAll()
    editor.commands.toggleSpoiler()

    expect(editor.getHTML()).toContain('<tg-spoiler>Secret</tg-spoiler>')

    editor.commands.unsetSpoiler()

    expect(editor.getHTML()).toBe('<p>Secret</p>')
  })
})
