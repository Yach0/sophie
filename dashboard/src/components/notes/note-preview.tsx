/**
 * Note Preview Component
 * Shows a preview of the note as a chat bubble
 */

import type { MessageButton } from '@/components/telegram-editor/types'
import type {
  ResolvedTelegramMediaMap,
  TelegramMediaType,
} from '@/lib/telegram-media'
import { ChatBubble } from '@/components/chat-bubble'

interface NotePreviewProps {
  html: string
  buttons?: Array<MessageButton>
  resolvedMedia?: ResolvedTelegramMediaMap | null
  mediaId?: string | null
  contentType?: TelegramMediaType | null
}

export function NotePreview({
  html,
  buttons,
  resolvedMedia,
  mediaId,
  contentType,
}: NotePreviewProps) {
  return (
    <div className="relative flex min-h-37.5 items-center justify-center overflow-hidden rounded-2xl border bg-muted/30 p-4">
      <ChatBubble
        content={html}
        isUser={false}
        timestamp="12:00"
        avatarUrl="/sophie.jpg"
        buttons={buttons}
        mediaId={mediaId}
        contentType={contentType}
        resolvedMedia={resolvedMedia}
      />
    </div>
  )
}
