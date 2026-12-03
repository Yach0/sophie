import {
  IconBold,
  IconCode,
  IconEyeOff,
  IconFileCode,
  IconFold,
  IconItalic,
  IconLink,
  IconMoodSmile,
  IconQuote,
  IconStrikethrough,
  IconUnderline,
} from '@tabler/icons-react'
import * as React from 'react'
import { t } from 'ttag'
import { shortcutTitle } from './shortcuts'
import { useAddTelegramEditorMedia } from './media-context'
import type { Editor } from '@tiptap/react'
import type { ResolvedTelegramMedia } from '@/lib/telegram-media'
import { EmojiPicker } from '@/components/telegram-editor/emoji-picker.tsx'
import { Button } from '@/components/animate-ui/components/buttons/button'
import { Input } from '@/components/ui/input'
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '@/components/ui/popover'
import { cn } from '@/lib/utils'
import { useLocale } from '@/shared/i18n'

interface ToolbarButtonProps {
  onClick: () => void
  isActive?: boolean
  disabled?: boolean
  title: string
  children: React.ReactNode
}

function ToolbarButton({
  onClick,
  isActive,
  disabled,
  title,
  children,
}: ToolbarButtonProps) {
  return (
    <Button
      type="button"
      variant={isActive ? 'secondary' : 'ghost'}
      size="sm"
      onClick={onClick}
      disabled={disabled}
      title={title}
      className={cn('h-8 px-2', !isActive && 'text-muted-foreground')}
    >
      {children}
    </Button>
  )
}

interface ToolbarProps {
  editor: Editor
  defaultCodeLanguage?: string
  maxChars?: number
}

function isValidUrl(candidate: string) {
  try {
    new URL(candidate)
    return true
  } catch (_e) {
    return false
  }
}

export function Toolbar({
  editor,
  defaultCodeLanguage,
  maxChars,
}: ToolbarProps) {
  useLocale()
  const [toolbarState, setToolbarState] = React.useReducer(
    (
      state: {
        showLinkEditor: boolean
        linkValue: string
        invalidLink: boolean
        showCodeLanguage: boolean
        codeLanguage: string
      },
      update: Partial<typeof state>,
    ) => ({ ...state, ...update }),
    {
      showLinkEditor: false,
      linkValue: '',
      invalidLink: false,
      showCodeLanguage: false,
      codeLanguage: defaultCodeLanguage || '',
    },
  )
  const {
    showLinkEditor,
    linkValue,
    invalidLink,
    showCodeLanguage,
    codeLanguage,
  } = toolbarState

  const addMedia = useAddTelegramEditorMedia()

  const onEmojiClick = (emojiData: { emoji: string }) => {
    editor.chain().focus().insertContent(emojiData.emoji).run()
  }

  const onCustomEmojiClick = (emoji: ResolvedTelegramMedia) => {
    if (!emoji.custom_emoji_id) return

    addMedia(emoji.custom_emoji_id, emoji)

    editor
      .chain()
      .focus()
      .insertContent({
        type: 'customEmoji',
        attrs: {
          emojiId: emoji.custom_emoji_id,
          fallback: emoji.emoji || '',
        },
      })
      .run()
  }

  const canRun = (callback: (instance: Editor) => void) => () => {
    callback(editor)
  }

  const isBlockquoteCollapsible =
    editor.isActive('blockquote') &&
    editor.getAttributes('blockquote').collapsible

  const toggleLinkEditor = React.useCallback(() => {
    const previousUrl = editor.getAttributes('link').href || ''
    setToolbarState({ linkValue: previousUrl })
    setToolbarState({ invalidLink: false })
    setToolbarState({ showLinkEditor: true })
  }, [editor])

  const applyLink = React.useCallback(() => {
    const url = linkValue.trim()
    setToolbarState({ invalidLink: false })

    if (url.length === 0) {
      editor.chain().focus().extendMarkRange('link').unsetLink().run()
      setToolbarState({ showLinkEditor: false })
      return
    }

    if (!isValidUrl(url)) {
      setToolbarState({ invalidLink: true })
      return
    }

    editor.chain().focus().extendMarkRange('link').setLink({ href: url }).run()
    setToolbarState({ showLinkEditor: false })
  }, [editor, linkValue])

  const toggleCodeBlock = React.useCallback(() => {
    const wasActive = editor.isActive('codeBlock')
    editor.chain().focus().toggleCodeBlock().run()
    const isActive = editor.isActive('codeBlock')

    if (!isActive && wasActive) {
      setToolbarState({ showCodeLanguage: false })
      return
    }

    if (isActive) {
      const lang =
        editor.getAttributes('codeBlock').language || defaultCodeLanguage || ''
      setToolbarState({ codeLanguage: lang })
      setToolbarState({ showCodeLanguage: true })
    }
  }, [defaultCodeLanguage, editor])

  const applyCodeLanguage = React.useCallback(() => {
    editor
      .chain()
      .focus()
      .updateAttributes('codeBlock', {
        language: codeLanguage || null,
      })
      .run()
    setToolbarState({ showCodeLanguage: false })
  }, [codeLanguage, editor])

  const clearCodeLanguage = React.useCallback(() => {
    setToolbarState({ codeLanguage: '' })
    editor
      .chain()
      .focus()
      .updateAttributes('codeBlock', { language: null })
      .run()
    setToolbarState({ showCodeLanguage: false })
  }, [editor])

  const canToggleBold = editor.can().chain().focus().toggleBold().run()
  const canToggleItalic = editor.can().chain().focus().toggleItalic().run()
  const canToggleUnderline = editor
    .can()
    .chain()
    .focus()
    .toggleUnderline()
    .run()
  const canToggleStrike = editor.can().chain().focus().toggleStrike().run()
  const canToggleCode = editor.can().chain().focus().toggleCode().run()
  const canToggleCodeBlock = editor
    .can()
    .chain()
    .focus()
    .toggleCodeBlock()
    .run()
  const canToggleBlockquote = editor
    .can()
    .chain()
    .focus()
    .toggleBlockquote()
    .run()

  return (
    <div className="border-b bg-muted/30">
      <div className="flex flex-wrap items-center gap-0.5 px-2 py-1.5">
        <div className="flex flex-1 flex-wrap items-center gap-0.5">
          <ToolbarButton
            onClick={canRun((instance) =>
              instance.chain().focus().toggleBold().run(),
            )}
            isActive={editor.isActive('bold')}
            disabled={!canToggleBold}
            title={shortcutTitle('bold', t`Bold`)}
          >
            <IconBold size={18} />
          </ToolbarButton>

          <ToolbarButton
            onClick={canRun((instance) =>
              instance.chain().focus().toggleItalic().run(),
            )}
            isActive={editor.isActive('italic')}
            disabled={!canToggleItalic}
            title={shortcutTitle('italic', t`Italic`)}
          >
            <IconItalic size={18} />
          </ToolbarButton>

          <ToolbarButton
            onClick={canRun((instance) =>
              instance.chain().focus().toggleUnderline().run(),
            )}
            isActive={editor.isActive('underline')}
            disabled={!canToggleUnderline}
            title={shortcutTitle('underline', t`Underline`)}
          >
            <IconUnderline size={18} />
          </ToolbarButton>

          <ToolbarButton
            onClick={canRun((instance) =>
              instance.chain().focus().toggleStrike().run(),
            )}
            isActive={editor.isActive('strike')}
            disabled={!canToggleStrike}
            title={shortcutTitle('strike', t`Strikethrough`)}
          >
            <IconStrikethrough size={18} />
          </ToolbarButton>

          <div className="mx-1 h-6 w-px bg-border" />

          <ToolbarButton
            onClick={toggleLinkEditor}
            isActive={editor.isActive('link')}
            title={shortcutTitle('link', t`Link`)}
          >
            <IconLink size={18} />
          </ToolbarButton>

          <Popover>
            <PopoverTrigger
              render={
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  title={t`Emoji`}
                  className="h-8 px-2 text-muted-foreground"
                >
                  <IconMoodSmile size={18} />
                </Button>
              }
            />
            <PopoverContent
              side="bottom"
              align="start"
              className="p-0 shadow-none"
            >
              <EmojiPicker
                onEmojiSelect={onEmojiClick}
                onCustomEmojiSelect={onCustomEmojiClick}
                className="h-[350px] w-72 border-none shadow-none"
              />
            </PopoverContent>
          </Popover>

          <div className="mx-1 h-6 w-px bg-border" />

          <ToolbarButton
            onClick={canRun((instance) =>
              instance.chain().focus().toggleCode().run(),
            )}
            isActive={editor.isActive('code')}
            disabled={!canToggleCode}
            title={shortcutTitle('code', t`Inline Code`)}
          >
            <IconCode size={18} />
          </ToolbarButton>

          <ToolbarButton
            onClick={toggleCodeBlock}
            isActive={editor.isActive('codeBlock')}
            disabled={!canToggleCodeBlock}
            title={shortcutTitle('codeBlock', t`Code Block`)}
          >
            <IconFileCode size={18} />
          </ToolbarButton>

          <div className="mx-1 h-6 w-px bg-border" />

          <ToolbarButton
            onClick={canRun((instance) =>
              instance.chain().focus().toggleSpoiler().run(),
            )}
            isActive={editor.isActive('spoiler')}
            title={shortcutTitle('spoiler', t`Spoiler`)}
          >
            <IconEyeOff size={18} />
          </ToolbarButton>

          <ToolbarButton
            onClick={canRun((instance) =>
              instance.chain().focus().toggleBlockquote().run(),
            )}
            isActive={editor.isActive('blockquote')}
            disabled={!canToggleBlockquote}
            title={shortcutTitle('blockquote', t`Quote`)}
          >
            <IconQuote size={18} />
          </ToolbarButton>

          {editor.isActive('blockquote') && (
            <ToolbarButton
              onClick={canRun((instance) =>
                instance.chain().focus().toggleBlockquoteCollapsible().run(),
              )}
              isActive={isBlockquoteCollapsible}
              title={t`Toggle Collapsible Quote`}
            >
              <IconFold size={18} />
            </ToolbarButton>
          )}
        </div>

        {maxChars && (
          <div className="px-2 text-xs text-muted-foreground select-none">
            {editor.storage.characterCount.characters()} / {maxChars}
          </div>
        )}
      </div>

      {showLinkEditor && (
        <div className="flex items-start gap-2 border-t bg-muted/40 px-2 py-2">
          <div className="flex-1 space-y-1">
            <Input
              placeholder="https://example.com"
              value={linkValue}
              onChange={(e) => setToolbarState({ linkValue: e.target.value })}
              onKeyDown={(e) => {
                if (e.key === 'Enter') applyLink()
                if (e.key === 'Escape')
                  setToolbarState({ showLinkEditor: false })
              }}
              aria-invalid={invalidLink}
            />
            {invalidLink && (
              <p className="text-xs text-destructive" role="alert">
                {t`Enter a valid URL (https://...)`}
              </p>
            )}
          </div>
          <div className="flex gap-1">
            <Button size="sm" variant="secondary" onClick={applyLink}>
              {t`Apply`}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                editor.chain().focus().extendMarkRange('link').unsetLink().run()
                setToolbarState({ showLinkEditor: false })
              }}
            >
              {t`Clear`}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setToolbarState({ showLinkEditor: false })}
            >
              {t`Cancel`}
            </Button>
          </div>
        </div>
      )}

      {showCodeLanguage && editor.isActive('codeBlock') && (
        <div className="flex items-start gap-2 border-t bg-muted/40 px-2 py-2">
          <div className="flex-1 space-y-1">
            <Input
              placeholder={t`Language (e.g. javascript, python)`}
              value={codeLanguage}
              onChange={(e) =>
                setToolbarState({ codeLanguage: e.target.value })
              }
              onKeyDown={(e) => {
                if (e.key === 'Enter') applyCodeLanguage()
                if (e.key === 'Escape')
                  setToolbarState({ showCodeLanguage: false })
              }}
            />
            <p className="text-xs text-muted-foreground">
              {t`Leave empty to remove the language label.`}
            </p>
          </div>
          <div className="flex gap-1">
            <Button size="sm" variant="secondary" onClick={applyCodeLanguage}>
              {t`Save`}
            </Button>
            <Button size="sm" variant="ghost" onClick={clearCodeLanguage}>
              {t`Clear`}
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setToolbarState({ showCodeLanguage: false })}
            >
              {t`Close`}
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
