import { EditorContent, useEditor } from '@tiptap/react'
import * as React from 'react'

import { createTelegramExtensions } from './extensions'
import {
  TelegramEditorMediaProvider,
  useHasTelegramEditorMediaProvider,
} from './media-context'
import { editorContainerClassName, editorContentClassName } from './styles'
import { Toolbar } from './toolbar'
import { ButtonsEditor } from './buttons-editor'
import type { Editor } from '@tiptap/core'
import type { MessageButton } from './types'
import type { ResolvedTelegramMediaMap } from '@/lib/telegram-media'

export interface TelegramMarkdownEditorProps {
  defaultValue?: string
  value?: string
  onChange?: (html: string) => void
  onReady?: (editor: Editor) => void
  placeholder?: string
  className?: string
  editorClassName?: string
  defaultCodeLanguage?: string
  debounce?: number
  readOnly?: boolean
  maxChars?: number
  buttons?: Array<MessageButton>
  onButtonsChange?: (buttons: Array<MessageButton>) => void
  resolvedMedia?: ResolvedTelegramMediaMap | null
}

const DEFAULT_DEBOUNCE = 150

export function TelegramMarkdownEditor({
  defaultValue = '',
  value,
  onChange,
  onReady,
  placeholder = 'Write your message...',
  className,
  editorClassName,
  defaultCodeLanguage = '',
  debounce = DEFAULT_DEBOUNCE,
  readOnly = false,
  maxChars,
  buttons,
  onButtonsChange,
  resolvedMedia,
}: TelegramMarkdownEditorProps) {
  const lastValueRef = React.useRef<string>(value ?? defaultValue)
  const debounceRef = React.useRef<ReturnType<typeof setTimeout> | null>(null)
  const [isEmpty, setIsEmpty] = React.useState(true)
  const [isFocused, setIsFocused] = React.useState(false)

  const editor = useEditor({
    extensions: createTelegramExtensions({
      defaultCodeLanguage,
      maxChars,
    }),
    content: value ?? defaultValue,
    immediatelyRender: false,
    editable: !readOnly,
    onCreate: ({ editor: e }) => {
      setIsEmpty(e.isEmpty)
      setIsFocused(e.isFocused)
    },
    onUpdate: ({ editor: e }) => {
      const html = e.getHTML()
      lastValueRef.current = html
      setIsEmpty(e.isEmpty)

      if (!onChange) return

      if (debounce <= 0) {
        onChange(html)
        return
      }

      if (debounceRef.current) {
        clearTimeout(debounceRef.current)
      }

      debounceRef.current = setTimeout(() => {
        onChange(html)
      }, debounce)
    },
    editorProps: {
      attributes: {
        class: editorContentClassName(editorClassName),
      },
    },
    onFocus: ({ editor: e }) => {
      setIsFocused(e.isFocused)
    },
    onBlur: ({ editor: e }) => {
      setIsFocused(e.isFocused)
    },
  })

  React.useEffect(() => {
    return () => {
      if (debounceRef.current) {
        clearTimeout(debounceRef.current)
      }
    }
  }, [])

  React.useEffect(() => {
    if (!editor) return
    if (value === undefined) return
    if (value === lastValueRef.current) return

    lastValueRef.current = value
    editor.commands.setContent(value, {
      emitUpdate: false,
      parseOptions: { preserveWhitespace: true },
    })
    setIsEmpty(editor.isEmpty)
  }, [editor, value])

  React.useEffect(() => {
    if (!editor || !onReady) return
    onReady(editor)
  }, [editor, onReady])

  const showPlaceholder = isEmpty && !isFocused
  const hasExternalProvider = useHasTelegramEditorMediaProvider()

  const editorContent = (
    <div className={editorContainerClassName(className)}>
      {!readOnly && editor && (
        <Toolbar
          editor={editor}
          defaultCodeLanguage={defaultCodeLanguage}
          maxChars={maxChars}
        />
      )}
      <div className="relative">
        <EditorContent editor={editor} />
        {showPlaceholder && (
          <div className="pointer-events-none absolute left-3 top-2 text-sm text-muted-foreground">
            {placeholder}
          </div>
        )}
      </div>
      {buttons && onButtonsChange && (
        <ButtonsEditor buttons={buttons} onChange={onButtonsChange} />
      )}
    </div>
  )

  if (hasExternalProvider) {
    return editorContent
  }

  return (
    <TelegramEditorMediaProvider resolvedMedia={resolvedMedia}>
      {editorContent}
    </TelegramEditorMediaProvider>
  )
}
