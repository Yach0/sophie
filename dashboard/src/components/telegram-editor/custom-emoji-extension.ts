import { Node, mergeAttributes } from '@tiptap/core'
import { ReactNodeViewRenderer } from '@tiptap/react'
import { CustomEmojiNodeView } from './custom-emoji-node-view'

export const CustomEmoji = Node.create({
  name: 'customEmoji',

  inline: true,

  group: 'inline',

  atom: true,

  selectable: true,

  addAttributes() {
    return {
      emojiId: {
        default: null,
        parseHTML: (element) =>
          element.getAttribute('emoji-id') || element.getAttribute('emoji_id'),
        renderHTML: (attributes) => {
          if (!attributes.emojiId) return {}
          return { 'emoji-id': attributes.emojiId }
        },
      },
      fallback: {
        default: '',
        parseHTML: (element) => element.textContent || '',
      },
    }
  },

  parseHTML() {
    return [{ tag: 'tg-emoji[emoji-id]' }, { tag: 'tg-emoji[emoji_id]' }]
  },

  renderHTML({ HTMLAttributes, node }) {
    return [
      'tg-emoji',
      mergeAttributes(HTMLAttributes),
      node.attrs.fallback || '',
    ]
  },

  addNodeView() {
    return ReactNodeViewRenderer(CustomEmojiNodeView)
  },
})
