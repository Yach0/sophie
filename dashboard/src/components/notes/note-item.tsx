/**
 * Note Item Component
 * Individual note item component for the notes list
 */

import { IconNote } from '@tabler/icons-react'
import { useIsFetching } from '@tanstack/react-query'
import { Loader2 } from 'lucide-react'
import type { NoteResponse, NoteWithResolvedMedia } from '@/lib/telegram-media'
import { cn } from '@/lib/utils'
import { $api } from '@/lib/api'

interface NoteItemProps {
  note: NoteResponse
  selectedChatId: string | null
  activeNoteId?: string
  isFirstItem: boolean
  isLastItem: boolean
  isSingleItem: boolean
  onStartEdit: (note: NoteResponse) => void
  isSidebar?: boolean
}

export function NoteItem({
  note,
  selectedChatId,
  activeNoteId,
  isFirstItem,
  isLastItem,
  isSingleItem,
  onStartEdit,
  isSidebar,
}: NoteItemProps) {
  const isActive = activeNoteId === note.id
  const isFetching = useIsFetching({
    queryKey: $api.queryOptions('get', '/notes/{chat_iid}/{note_id}', {
      params: {
        path: { chat_iid: selectedChatId!, note_id: note.id! },
      },
    }).queryKey,
  })
  const isLoading = isFetching > 0

  return (
    <button
      type="button"
      onClick={() => onStartEdit(note)}
      className={cn(
        'w-full cursor-pointer p-4 transition-colors lg:border text-left',
        isActive
          ? 'bg-primary/10 text-primary lg:border-primary'
          : 'bg-secondary/30 hover:bg-accent active:bg-accent/50 border-border',
        isSingleItem
          ? 'rounded-2xl'
          : isFirstItem
            ? 'rounded-t-2xl rounded-b-sm'
            : isLastItem
              ? 'rounded-b-2xl rounded-t-sm'
              : 'rounded-sm',
      )}
    >
      <NoteItemContent
        note={note}
        isActive={isActive}
        isLoading={isLoading}
        isSidebar={isSidebar}
      />
    </button>
  )
}

interface NoteItemContentProps {
  note: NoteResponse
  isActive: boolean
  isLoading: boolean
  isSidebar?: boolean
}

export function NoteItemContent({
  note,
  isActive,
  isLoading,
  isSidebar,
}: NoteItemContentProps) {
  return (
    <div className="flex items-center gap-3">
      {!isSidebar && <NoteItemIcon isActive={isActive} isLoading={isLoading} />}
      <NoteItemDetails note={note} isActive={isActive} isSidebar={isSidebar} />
    </div>
  )
}

interface NoteItemIconProps {
  isActive: boolean
  isLoading: boolean
}

export function NoteItemIcon({ isActive, isLoading }: NoteItemIconProps) {
  return (
    <div
      className={cn(
        'flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary',
        isActive && 'bg-primary text-primary-foreground',
      )}
    >
      {isLoading ? (
        <Loader2 className="h-5 w-5 animate-spin" />
      ) : (
        <IconNote size={20} />
      )}
    </div>
  )
}

interface NoteItemDetailsProps {
  note: NoteResponse
  isActive: boolean
  isSidebar?: boolean
}

export function NoteItemDetails({
  note,
  isActive,
  isSidebar,
}: NoteItemDetailsProps) {
  const noteWithMedia = note as NoteWithResolvedMedia

  return (
    <div className="flex-1 overflow-hidden">
      <div className="flex items-center justify-between">
        <div className="truncate font-semibold text-base flex items-center gap-2">
          #{note.names[0]}
          {isSidebar && <NoteItemLoadingSpinner />}
        </div>
      </div>
      {!isSidebar && note.description && (
        <NoteItemDescription description={note.description} />
      )}
      {(note.text || note.file?.type === 'sticker') && (
        <NoteItemPreview
          text={note.text ?? null}
          isActive={isActive}
          hasSticker={note.file?.type === 'sticker'}
          resolvedMedia={noteWithMedia.resolved_media}
          stickerFileId={note.file?.type === 'sticker' ? note.file.id : null}
        />
      )}
    </div>
  )
}

export function NoteItemLoadingSpinner() {
  const isFetching = useIsFetching()
  const isLoading = isFetching > 0

  if (!isLoading) return null

  return <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />
}

function NoteItemDescription({ description }: { description: string }) {
  return (
    <div className="line-clamp-1 text-sm text-muted-foreground">
      {description}
    </div>
  )
}

function NoteItemPreview({
  text,
  isActive,
  hasSticker,
  resolvedMedia,
  stickerFileId,
}: {
  text: string | null
  isActive: boolean
  hasSticker?: boolean
  resolvedMedia?: NoteWithResolvedMedia['resolved_media']
  stickerFileId?: string | null
}) {
  const stickerEmoji = stickerFileId
    ? resolvedMedia?.[stickerFileId]?.emoji
    : null

  return (
    <div
      className={cn(
        'line-clamp-1 text-xs italic',
        isActive ? 'text-primary/70' : 'text-muted-foreground/70',
      )}
    >
      {text?.replace(/<[^>]*>/g, '') ||
        (hasSticker ? stickerEmoji || '[Sticker]' : '')}
    </div>
  )
}
