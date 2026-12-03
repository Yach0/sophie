import { useMemo } from 'react'
import { BubbleBackground } from './bubble-background'
import { BubbleContent } from './bubble-content'
import { MessageButtons } from './message-buttons'
import { useBubbleGeometry, useChatContent } from './hooks'
import type { MessageButton } from '@/components/telegram-editor/types'
import type {
  ResolvedTelegramMediaMap,
  TelegramMediaType,
} from '@/lib/telegram-media'
import { countEmojis } from '@/lib/emoji-utils'
import {
  getTelegramFileProxyUrl,
  normalizeResolvedMedia,
  resolveTelegramMedia,
} from '@/lib/telegram-media'
import { useTelegramEditorMedia } from '@/components/telegram-editor/media-context'
import { cn } from '@/lib/utils'

export interface ChatBubbleProps {
  content?: string
  timestamp?: string
  isUser?: boolean
  isRead?: boolean
  avatarUrl?: string
  className?: string
  stackMode?: 'first' | 'middle' | 'last' | 'single'
  buttons?: Array<MessageButton>
  mediaId?: string | null
  contentType?: TelegramMediaType | null
  resolvedMedia?: ResolvedTelegramMediaMap | null
}

export function ChatBubble({
  content,
  timestamp,
  isUser,
  isRead,
  avatarUrl,
  className,
  stackMode = 'single',
  buttons,
  mediaId,
  contentType,
  resolvedMedia,
}: ChatBubbleProps) {
  const showAvatar =
    avatarUrl && (stackMode === 'single' || stackMode === 'last')

  const editorMedia = useTelegramEditorMedia()
  const resolvedMediaMap = useMemo(
    () => ({ ...normalizeResolvedMedia(resolvedMedia), ...editorMedia }),
    [resolvedMedia, editorMedia],
  )
  const media = resolveTelegramMedia(mediaId, contentType, resolvedMediaMap)
  const mediaUrl = getTelegramFileProxyUrl(mediaId)
  const hasSticker = contentType === 'sticker'
  const showTail =
    (stackMode === 'single' || stackMode === 'last') &&
    (!buttons || buttons.length === 0) &&
    !hasSticker

  const { containerRef, bubblePath } = useBubbleGeometry({
    isUser,
    stackMode,
    showTail,
  })
  const { processedContent, handleContentClick } = useChatContent(
    content,
    resolvedMediaMap,
  )

  const emojiCount = useMemo(() => countEmojis(content || ''), [content])
  const isBigEmoji = emojiCount > 0 && emojiCount <= 3
  const hasTransparentBubble = isBigEmoji || hasSticker

  return (
    <div
      className={cn(
        'flex w-full items-end mb-2',
        isUser ? 'flex-row-reverse' : 'flex-row',
        (stackMode === 'first' || stackMode === 'middle') && 'mb-0.5',
      )}
    >
      {showAvatar && (
        <div className={cn('shrink-0 mb-1', isUser ? 'ml-1' : 'mr-1')}>
          <img
            src={avatarUrl}
            alt="Avatar"
            className="h-10 w-10 rounded-full object-cover border bg-muted shadow-sm"
          />
        </div>
      )}
      {!showAvatar && (
        <div className={cn('shrink-0', isUser ? 'ml-1' : 'mr-1', 'w-10')} />
      )}

      {/* Bubble Container */}
      <div
        className={cn(
          'flex flex-col max-w-[85%]',
          isUser ? 'ml-3' : 'mr-3',
          className,
        )}
      >
        <div
          ref={containerRef}
          className={cn(
            'relative group drop-shadow-sm dark:drop-shadow-none',
            hasTransparentBubble && 'drop-shadow-none',
          )}
        >
          {!hasTransparentBubble && (
            <BubbleBackground bubblePath={bubblePath} isUser={isUser} />
          )}

          <BubbleContent
            processedContent={processedContent}
            handleContentClick={handleContentClick}
            media={media}
            mediaUrl={mediaUrl}
            contentType={contentType}
            timestamp={timestamp}
            isUser={isUser}
            isRead={isRead}
            isBigEmoji={isBigEmoji}
          />
        </div>
        {buttons && buttons.length > 0 && (
          <MessageButtons buttons={buttons} isUser={isUser} />
        )}
      </div>
    </div>
  )
}
