import { NodeViewWrapper } from '@tiptap/react'
import { useTelegramEditorMedia } from './media-context'
import type { NodeViewProps } from '@tiptap/react'
import { TelegramMediaAsset } from '@/components/telegram-media/asset'
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '@/components/ui/popover'
import { cn } from '@/lib/utils'

export function CustomEmojiNodeView({ node, selected }: NodeViewProps) {
  const resolvedMedia = useTelegramEditorMedia()
  const emojiId = node.attrs.emojiId as string | null
  const fallback = (node.attrs.fallback as string | null) || ''
  const media = emojiId ? resolvedMedia[emojiId] : undefined

  return (
    <NodeViewWrapper
      as="span"
      className={cn(
        'inline-flex align-middle rounded-sm px-0.5 outline outline-1 outline-dashed outline-foreground/20',
        selected && 'outline-primary/50 ring-2 ring-primary/20',
      )}
      contentEditable={false}
    >
      <Popover>
        <PopoverTrigger
          render={
            <button
              type="button"
              className="inline-flex cursor-pointer items-center justify-center rounded-sm outline-none transition-transform hover:scale-110 focus-visible:ring-2 focus-visible:ring-primary/40"
              aria-label={
                fallback ? `Custom emoji ${fallback}` : 'Custom emoji'
              }
            />
          }
        >
          {media ? (
            <TelegramMediaAsset
              media={media}
              inline
              title={fallback || media.emoji || 'Custom emoji'}
            />
          ) : (
            <span className="inline-flex size-[1.35em] items-center justify-center text-[1em] leading-none">
              {fallback || '?'}
            </span>
          )}
        </PopoverTrigger>
        <PopoverContent className="px-2.5 py-1.5 text-xs" sideOffset={8}>
          <div className="flex items-center gap-2">
            <span className="text-base leading-none">
              {fallback || media?.emoji || '?'}
            </span>
            <span className="text-muted-foreground">Original emoji</span>
          </div>
        </PopoverContent>
      </Popover>
    </NodeViewWrapper>
  )
}
