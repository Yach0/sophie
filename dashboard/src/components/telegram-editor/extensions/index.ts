import CodeBlockLowlight from '@tiptap/extension-code-block-lowlight'
import CharacterCount from '@tiptap/extension-character-count'
import Link from '@tiptap/extension-link'
import Underline from '@tiptap/extension-underline'
import StarterKit from '@tiptap/starter-kit'
import { common, createLowlight } from 'lowlight'

import { CollapsibleBlockquote } from '../blockquote-extension'
import { CustomEmoji } from '../custom-emoji-extension'
import { Spoiler } from '../spoiler-extension'

const lowlight = createLowlight(common)

export interface TelegramExtensionOptions {
  defaultCodeLanguage?: string
  linkClassName?: string
  maxChars?: number
}

export function createTelegramExtensions({
  defaultCodeLanguage,
  linkClassName = 'text-primary underline cursor-pointer',
  maxChars,
}: TelegramExtensionOptions = {}) {
  return [
    StarterKit.configure({
      codeBlock: false,
      blockquote: false,
      bulletList: false,
      orderedList: false,
      listItem: false,
      link: false,
      underline: false,
    }),
    CharacterCount.configure({
      limit: maxChars,
    }),
    CollapsibleBlockquote,
    CodeBlockLowlight.configure({
      lowlight,
      defaultLanguage: defaultCodeLanguage || undefined,
    }),
    CustomEmoji,
    Underline,
    Link.configure({
      openOnClick: false,
      HTMLAttributes: {
        class: linkClassName,
      },
    }),
    Spoiler,
  ]
}

export { lowlight }
