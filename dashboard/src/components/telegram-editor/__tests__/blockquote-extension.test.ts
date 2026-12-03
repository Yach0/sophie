import { Editor } from '@tiptap/core'
import StarterKit from '@tiptap/starter-kit'
import { afterEach, describe, expect, it } from 'vitest'

import { CollapsibleBlockquote } from '../blockquote-extension'
import { ensureDom } from './test-dom'

// Set up DOM before importing TipTap
ensureDom()

// const attrs = (CollapsibleBlockquote.config.addAttributes as any)?.bind({
//   name: 'blockquote',
//   options: {},
// })()

// if (!attrs) {
//   throw new Error('CollapsibleBlockquote addAttributes is undefined')
// }

describe('CollapsibleBlockquote attributes', () => {
  it('parses collapsible attribute from element', () => {
    const attrs = (CollapsibleBlockquote.config.addAttributes as any)?.bind({
      name: 'blockquote',
      options: {},
    })()

    if (!attrs || !('collapsible' in attrs)) {
      throw new Error(
        'CollapsibleBlockquote collapsible attribute is undefined',
      )
    }

    const element = {
      hasAttribute: (name: string) => name === 'collapsible',
      getAttribute: (_name: string) => null,
    } as unknown as Element

    expect(attrs.collapsible.parseHTML(element)).toBe(true)
  })

  it('parses data-collapsible attribute', () => {
    const attrs = (CollapsibleBlockquote.config.addAttributes as any)?.bind({
      name: 'blockquote',
      options: {},
    })()

    if (!attrs || !('collapsible' in attrs)) {
      throw new Error(
        'CollapsibleBlockquote collapsible attribute is undefined',
      )
    }

    const element = {
      hasAttribute: (_name: string) => false,
      getAttribute: (name: string) =>
        name === 'data-collapsible' ? 'true' : null,
    } as unknown as Element

    expect(attrs.collapsible.parseHTML(element)).toBe(true)
  })

  it('renders collapsible attribute when true', () => {
    const attrs = (CollapsibleBlockquote.config.addAttributes as any)?.bind({
      name: 'blockquote',
      options: {},
    })()

    if (!attrs || !('collapsible' in attrs)) {
      throw new Error(
        'CollapsibleBlockquote collapsible attribute is undefined',
      )
    }

    expect(attrs.collapsible.renderHTML({ collapsible: true })).toEqual({
      'data-collapsible': 'true',
    })
  })

  it('renders nothing when collapsible is false', () => {
    const attrs = (CollapsibleBlockquote.config.addAttributes as any)?.bind({
      name: 'blockquote',
      options: {},
    })()

    if (!attrs || !('collapsible' in attrs)) {
      throw new Error(
        'CollapsibleBlockquote collapsible attribute is undefined',
      )
    }

    expect(attrs.collapsible.renderHTML({ collapsible: false })).toEqual({})
  })
})

const editors: Array<Editor> = []

afterEach(() => {
  for (const editor of editors.splice(0)) editor.destroy()
})

function createBlockquoteEditor(content: string) {
  ensureDom()
  const editor = new Editor({
    extensions: [
      StarterKit.configure({ blockquote: false }),
      CollapsibleBlockquote,
    ],
    content,
  })
  editors.push(editor)
  return editor
}

describe('CollapsibleBlockquote commands', () => {
  it('toggles collapsible attribute', () => {
    const editor = createBlockquoteEditor('<blockquote>Quote</blockquote>')

    expect(editor.getAttributes('blockquote').collapsible).toBe(false)

    editor.commands.toggleBlockquoteCollapsible()
    expect(editor.getAttributes('blockquote').collapsible).toBe(true)

    editor.commands.toggleBlockquoteCollapsible()
    expect(editor.getAttributes('blockquote').collapsible).toBe(false)
  })

  it('sets collapsible explicitly', () => {
    const editor = createBlockquoteEditor('<blockquote>Quote</blockquote>')

    editor.commands.setBlockquoteCollapsible(true)
    expect(editor.getAttributes('blockquote').collapsible).toBe(true)

    editor.commands.setBlockquoteCollapsible(false)
    expect(editor.getAttributes('blockquote').collapsible).toBe(false)
  })

  it('can toggle blockquote', () => {
    const editor = createBlockquoteEditor('<p>Text</p>')

    expect(editor.isActive('blockquote')).toBe(false)

    editor.commands.toggleBlockquote()
    expect(editor.isActive('blockquote')).toBe(true)

    editor.commands.toggleBlockquote()
    expect(editor.isActive('blockquote')).toBe(false)
  })
})
