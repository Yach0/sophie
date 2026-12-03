import { Mark, mergeAttributes } from '@tiptap/core'
import { getShortcut } from './shortcuts'

declare module '@tiptap/core' {
  interface Commands<ReturnType> {
    spoiler: {
      setSpoiler: () => ReturnType
      toggleSpoiler: () => ReturnType
      unsetSpoiler: () => ReturnType
    }
  }
}

export interface SpoilerOptions {
  HTMLAttributes: Record<string, unknown>
}

export const Spoiler = Mark.create<SpoilerOptions>({
  name: 'spoiler',

  addOptions() {
    return {
      HTMLAttributes: {},
    }
  },

  parseHTML() {
    return [
      {
        tag: 'tg-spoiler',
      },
      {
        tag: 'span[data-spoiler]',
      },
    ]
  },

  renderHTML({ HTMLAttributes }) {
    return [
      'tg-spoiler',
      mergeAttributes(this.options.HTMLAttributes, HTMLAttributes),
      0,
    ]
  },

  addCommands() {
    return {
      setSpoiler:
        () =>
        ({ commands }: any) => {
          return commands.setMark(this.name)
        },
      toggleSpoiler:
        () =>
        ({ commands }: any) => {
          return commands.toggleMark(this.name)
        },
      unsetSpoiler:
        () =>
        ({ commands }: any) => {
          return commands.unsetMark(this.name)
        },
    }
  },

  addKeyboardShortcuts() {
    return {
      [getShortcut('spoiler')]: () => this.editor.commands.toggleSpoiler(),
    }
  },
})
