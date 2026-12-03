import { Blockquote } from '@tiptap/extension-blockquote'

declare module '@tiptap/core' {
  interface Commands<ReturnType> {
    blockquote: {
      /**
       * Set a blockquote
       */
      setBlockquote: () => ReturnType
      /**
       * Toggle a blockquote
       */
      toggleBlockquote: () => ReturnType
      /**
       * Set a blockquote as collapsible
       */
      setBlockquoteCollapsible: (collapsible: boolean) => ReturnType
      /**
       * Toggle a blockquote's collapsible state
       */
      toggleBlockquoteCollapsible: () => ReturnType
    }
  }
}

export interface CollapsibleBlockquoteOptions {
  HTMLAttributes: Record<string, unknown>
}

export const CollapsibleBlockquote =
  Blockquote.extend<CollapsibleBlockquoteOptions>({
    name: 'blockquote',

    addAttributes() {
      return {
        collapsible: {
          default: false,
          parseHTML: (element) => {
            return (
              element.hasAttribute('collapsible') ||
              element.getAttribute('data-collapsible') === 'true'
            )
          },
          renderHTML: (attributes) => {
            if (!attributes.collapsible) {
              return {}
            }
            return { 'data-collapsible': 'true' }
          },
        },
      }
    },

    addCommands() {
      return {
        ...this.parent?.(),
        setBlockquoteCollapsible:
          (collapsible: boolean) =>
          ({ commands }: any) => {
            return commands.updateAttributes('blockquote', { collapsible })
          },
        toggleBlockquoteCollapsible:
          () =>
          ({ editor, commands }: any) => {
            const attrs = editor.getAttributes('blockquote')
            return commands.updateAttributes('blockquote', {
              collapsible: !attrs.collapsible,
            })
          },
      }
    },
  })
