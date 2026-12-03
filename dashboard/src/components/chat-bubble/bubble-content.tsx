import {
  IconCheck,
  IconChecks,
  IconFileDescription,
  IconPlayerPauseFilled,
  IconPlayerPlayFilled,
} from '@tabler/icons-react'
import * as React from 'react'
import type {
  ResolvedTelegramMedia,
  TelegramMediaType,
} from '@/lib/telegram-media'
import { TelegramMediaAsset } from '@/components/telegram-media/asset'
import { cn } from '@/lib/utils'
import './chat-content.css'

interface BubbleContentProps {
  processedContent: React.ReactNode
  handleContentClick: (
    e: React.MouseEvent<HTMLElement> | React.KeyboardEvent<HTMLElement>,
  ) => void
  media?: ResolvedTelegramMedia | null
  mediaUrl?: string | null
  contentType?: TelegramMediaType | null
  timestamp?: string
  isUser?: boolean
  isRead?: boolean
  isBigEmoji?: boolean
}

function assertNever(value: never): never {
  throw new Error(`Unsupported content type: ${String(value)}`)
}

function formatMediaTime(totalSeconds: number) {
  if (!Number.isFinite(totalSeconds) || totalSeconds <= 0) {
    return '0:00'
  }

  const minutes = Math.floor(totalSeconds / 60)
  const seconds = Math.floor(totalSeconds % 60)

  return `${minutes}:${seconds.toString().padStart(2, '0')}`
}

type AudioBubbleState = {
  isPlaying: boolean
  duration: number
  currentTime: number
}

type AudioBubbleStateUpdate = Partial<AudioBubbleState>

function audioBubbleReducer(
  state: AudioBubbleState,
  update: AudioBubbleStateUpdate,
): AudioBubbleState {
  return { ...state, ...update }
}

function AudioBubble({
  mediaUrl,
  isUser,
  type,
}: {
  mediaUrl: string
  isUser?: boolean
  type: 'audio' | 'voice'
}) {
  const audioRef = React.useRef<HTMLAudioElement>(null)
  const [{ isPlaying, duration, currentTime }, dispatchAudioState] =
    React.useReducer(audioBubbleReducer, {
      isPlaying: false,
      duration: 0,
      currentTime: 0,
    })

  React.useEffect(() => {
    const audio = audioRef.current
    if (!audio) {
      return
    }

    const handleLoadedMetadata = () => {
      dispatchAudioState({ duration: audio.duration || 0 })
    }

    const handleTimeUpdate = () => {
      dispatchAudioState({ currentTime: audio.currentTime || 0 })
    }

    const handleEnded = () => {
      dispatchAudioState({ isPlaying: false, currentTime: 0 })
    }

    const handlePause = () => {
      dispatchAudioState({ isPlaying: false })
    }

    const handlePlay = () => {
      dispatchAudioState({ isPlaying: true })
    }

    audio.addEventListener('loadedmetadata', handleLoadedMetadata)
    audio.addEventListener('timeupdate', handleTimeUpdate)
    audio.addEventListener('ended', handleEnded)
    audio.addEventListener('pause', handlePause)
    audio.addEventListener('play', handlePlay)

    return () => {
      audio.removeEventListener('loadedmetadata', handleLoadedMetadata)
      audio.removeEventListener('timeupdate', handleTimeUpdate)
      audio.removeEventListener('ended', handleEnded)
      audio.removeEventListener('pause', handlePause)
      audio.removeEventListener('play', handlePlay)
    }
  }, [])

  const togglePlayback = async () => {
    const audio = audioRef.current
    if (!audio) {
      return
    }

    if (audio.paused) {
      await audio.play()
      return
    }

    audio.pause()
  }

  const progressPercent = duration > 0 ? (currentTime / duration) * 100 : 0

  return (
    <div className="mb-2 flex min-w-60 items-center gap-3">
      <audio
        ref={audioRef}
        src={mediaUrl}
        preload="metadata"
        aria-label={type === 'voice' ? 'Voice message' : 'Audio file'}
      >
        <track kind="captions" />
      </audio>
      <button
        type="button"
        onClick={() => void togglePlayback()}
        className={cn(
          'flex size-12 shrink-0 items-center justify-center rounded-full transition-colors',
          isUser
            ? 'bg-white/25 text-white hover:bg-white/35'
            : 'bg-primary text-primary-foreground hover:bg-primary/90',
        )}
        aria-label={isPlaying ? 'Pause audio' : 'Play audio'}
      >
        {isPlaying ? (
          <IconPlayerPauseFilled className="size-6" />
        ) : (
          <IconPlayerPlayFilled className="size-6 translate-x-0.5" />
        )}
      </button>
      <div className="min-w-0 flex-1">
        <div className="mb-2 flex items-center justify-between gap-3">
          <span
            className={cn(
              'text-sm font-medium',
              isUser ? 'text-primary-foreground' : 'text-foreground',
            )}
          >
            {type === 'voice' ? 'Voice message' : 'Audio file'}
          </span>
          <span
            className={cn(
              'shrink-0 text-xs',
              isUser ? 'text-primary-foreground/80' : 'text-muted-foreground',
            )}
          >
            {formatMediaTime(duration || currentTime)}
          </span>
        </div>
        <div
          className={cn(
            'h-2 overflow-hidden rounded-full',
            isUser ? 'bg-white/25' : 'bg-foreground/15',
          )}
        >
          <div
            className={cn(
              'h-full rounded-full transition-[width]',
              isUser ? 'bg-primary-foreground' : 'bg-foreground/70',
            )}
            style={{ width: `${progressPercent}%` }}
          />
        </div>
      </div>
    </div>
  )
}

export function BubbleContent({
  processedContent,
  handleContentClick,
  media,
  mediaUrl,
  contentType,
  timestamp,
  isUser,
  isRead,
  isBigEmoji,
}: BubbleContentProps) {
  const hasSticker = contentType === 'sticker'
  const hasVisualMedia =
    contentType === 'photo' ||
    contentType === 'live_photo' ||
    contentType === 'video' ||
    contentType === 'video_note' ||
    contentType === 'animation'

  const mediaNode = (() => {
    if (!contentType) {
      return null
    }

    switch (contentType) {
      case 'sticker':
        return media ? (
          <TelegramMediaAsset
            media={media}
            className="w-24 max-w-24"
            title={media.emoji || 'Sticker'}
          />
        ) : null

      case 'photo':
      case 'live_photo':
        return mediaUrl ? (
          <div className="mb-2 w-full overflow-hidden rounded-t-2xl">
            <img
              src={mediaUrl}
              alt="Attachment"
              className="block h-auto w-full max-w-full object-cover"
            />
          </div>
        ) : null

      case 'video':
      case 'video_note':
      case 'animation':
        return mediaUrl ? (
          <div className="mb-2 w-full overflow-hidden rounded-t-2xl">
            <video
              src={mediaUrl}
              aria-label={
                contentType === 'animation'
                  ? 'Animation attachment'
                  : 'Video attachment'
              }
              autoPlay={contentType === 'animation'}
              controls
              loop={contentType === 'animation'}
              muted={contentType === 'animation'}
              playsInline
              className={cn(
                'block h-auto w-full max-w-full bg-black object-cover',
                contentType === 'video_note' && 'aspect-square rounded-full',
              )}
            >
              <track kind="captions" />
            </video>
          </div>
        ) : null

      case 'voice':
      case 'audio':
        return mediaUrl ? (
          <AudioBubble mediaUrl={mediaUrl} isUser={isUser} type={contentType} />
        ) : null

      case 'document':
        return mediaUrl ? (
          <a
            href={mediaUrl}
            target="_blank"
            rel="noreferrer"
            className={cn(
              'mb-2 inline-flex min-w-55 items-center gap-3 px-1 py-1 text-left',
              isUser ? 'text-primary-foreground' : 'text-foreground',
            )}
          >
            <span
              className={cn(
                'flex size-10 items-center justify-center rounded-full',
                isUser ? 'bg-white/20' : 'bg-foreground/10',
              )}
            >
              <IconFileDescription className="size-5" />
            </span>
            <span className="flex min-w-0 flex-col">
              <span className="font-medium">Document</span>
              <span
                className={cn(
                  'truncate text-xs',
                  isUser
                    ? 'text-primary-foreground/80'
                    : 'text-muted-foreground',
                )}
              >
                Open attachment
              </span>
            </span>
          </a>
        ) : null

      case 'unknown':
      case 'any':
      case 'text':
      case 'paid_media':
      case 'story':
      case 'checklist':
      case 'contact':
      case 'dice':
      case 'game':
      case 'poll':
      case 'venue':
      case 'location':
      case 'new_chat_members':
      case 'left_chat_member':
      case 'chat_owner_left':
      case 'chat_owner_changed':
      case 'new_chat_title':
      case 'new_chat_photo':
      case 'delete_chat_photo':
      case 'group_chat_created':
      case 'supergroup_chat_created':
      case 'channel_chat_created':
      case 'message_auto_delete_timer_changed':
      case 'migrate_to_chat_id':
      case 'migrate_from_chat_id':
      case 'pinned_message':
      case 'invoice':
      case 'successful_payment':
      case 'refunded_payment':
      case 'users_shared':
      case 'chat_shared':
      case 'gift':
      case 'unique_gift':
      case 'gift_upgrade_sent':
      case 'connected_website':
      case 'write_access_allowed':
      case 'passport_data':
      case 'proximity_alert_triggered':
      case 'boost_added':
      case 'chat_background_set':
      case 'checklist_tasks_done':
      case 'checklist_tasks_added':
      case 'direct_message_price_changed':
      case 'forum_topic_created':
      case 'forum_topic_edited':
      case 'forum_topic_closed':
      case 'forum_topic_reopened':
      case 'general_forum_topic_hidden':
      case 'general_forum_topic_unhidden':
      case 'giveaway_created':
      case 'giveaway':
      case 'giveaway_winners':
      case 'giveaway_completed':
      case 'paid_message_price_changed':
      case 'suggested_post_approved':
      case 'suggested_post_approval_failed':
      case 'suggested_post_declined':
      case 'suggested_post_paid':
      case 'suggested_post_refunded':
      case 'video_chat_scheduled':
      case 'video_chat_started':
      case 'video_chat_ended':
      case 'video_chat_participants_invited':
      case 'web_app_data':
      case 'rich_message':
      case 'user_shared':
      case 'managed_bot_created':
      case 'poll_option_added':
      case 'poll_option_deleted':
      case 'community_chat_added':
      case 'community_chat_removed':
      case 'community_chat_joined':
      case 'widget':
      case 'paid_messages_waived':
      case 'ton_wallet_transfer':
        return mediaUrl ? (
          <a
            href={mediaUrl}
            target="_blank"
            rel="noreferrer"
            className="mb-2 inline-flex rounded-md border px-3 py-2 text-sm text-foreground underline-offset-4 hover:underline"
          >
            Open attachment
          </a>
        ) : null

      default:
        return assertNever(contentType)
    }
  })()

  return (
    <div
      className={cn(
        'relative z-10 leading-relaxed',
        isBigEmoji || hasSticker
          ? 'flex items-end gap-2 p-0'
          : hasVisualMedia
            ? 'flex flex-col p-0'
            : 'p-2.5 text-sm',
        !isBigEmoji &&
          !hasSticker &&
          (isUser ? 'text-primary-foreground' : 'text-foreground'),
      )}
    >
      {!hasSticker ? mediaNode : null}
      <section
        className={cn(
          'chat-content wrap-break-word',
          isBigEmoji && 'text-6xl leading-tight',
          hasSticker && 'flex items-end gap-2',
          hasVisualMedia && processedContent && 'px-2.5 pb-2.5 text-sm',
        )}
        onClick={handleContentClick}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault()
            handleContentClick(e)
          }
        }}
        aria-label="Chat content"
      >
        {hasSticker ? mediaNode : null}
        {!hasSticker && processedContent ? <div>{processedContent}</div> : null}
      </section>

      <div
        className={cn(
          'mt-1 flex items-center justify-end gap-1 text-[10px] leading-none opacity-70',
          !isBigEmoji &&
            !hasSticker &&
            (isUser ? 'text-primary-foreground' : 'text-muted-foreground'),
          (isBigEmoji || hasSticker) &&
            'mb-1 mt-0 w-fit rounded-full bg-black/40 px-2 py-1 text-xs text-white opacity-100',
          hasVisualMedia && 'px-2.5 pb-2.5',
        )}
      >
        {timestamp && <span>{timestamp}</span>}
        {isUser &&
          (isRead ? (
            <IconChecks size={13} className="text-inherit" />
          ) : (
            <IconCheck size={13} className="text-inherit opacity-70" />
          ))}
      </div>
    </div>
  )
}
