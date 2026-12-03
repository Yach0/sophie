/**
 * Note Content Editor Component
 * Contains the Telegram markdown editor for note content
 */

import type { MessageButton } from '@/components/telegram-editor/types'
import type { ResolvedTelegramMediaMap } from '@/lib/telegram-media'
import { ButtonsEditor } from '@/components/telegram-editor/buttons-editor'
import { TelegramMarkdownEditor } from '@/components/telegram-editor'
import { Label } from '@/components/ui/label'

interface NoteContentEditorProps {
  html: string
  setHtml: (html: string) => void
  buttons: Array<MessageButton>
  setButtons: (buttons: Array<MessageButton>) => void
  resolvedMedia?: ResolvedTelegramMediaMap | null
  readOnly?: boolean
}

export function NoteContentEditor({
  html,
  setHtml,
  buttons,
  setButtons,
  resolvedMedia,
  readOnly = false,
}: NoteContentEditorProps) {
  return (
    <div className="grid gap-1.5">
      <Label>Message Content</Label>
      <div className="overflow-hidden">
        {readOnly ? (
          <div className="overflow-hidden rounded-xl border bg-background">
            <div className="flex min-h-37.5 items-center justify-center px-6 py-10 text-center text-sm text-muted-foreground">
              Sticker note can not have any text inside
            </div>
            <ButtonsEditor buttons={buttons} onChange={setButtons} />
          </div>
        ) : (
          <TelegramMarkdownEditor
            value={html}
            onChange={setHtml}
            buttons={buttons}
            onButtonsChange={setButtons}
            resolvedMedia={resolvedMedia}
          />
        )}
      </div>
    </div>
  )
}
