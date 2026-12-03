import { EmojiPicker as EmojiPickerPrimitive } from 'frimousse'
import { useQuery } from '@tanstack/react-query'
import { LoaderIcon, SearchIcon } from 'lucide-react'
import { useInView } from 'motion/react'
import * as React from 'react'
import { t } from 'ttag'
import type {
  EmojiPickerListCategoryHeaderProps,
  EmojiPickerListEmojiProps,
  EmojiPickerListRowProps,
} from 'frimousse'

import type { components } from '@/lib/api-schema'
import type { ResolvedTelegramMedia } from '@/lib/telegram-media'
import { api } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { TelegramMediaAsset } from '@/components/telegram-media/asset'
import { TELEGRAM_EMOJI_SETS } from '@/lib/emoji-sets'
import { cn } from '@/lib/utils'

type PickerMode = 'normal' | 'animated'
type StickerSetResponse = components['schemas']['StickerSetResponse']

interface EmojiPickerProps extends React.ComponentProps<
  typeof EmojiPickerPrimitive.Root
> {
  onCustomEmojiSelect?: (emoji: ResolvedTelegramMedia) => void
}

function EmojiPickerSearch({
  className,
  ...props
}: React.ComponentProps<typeof EmojiPickerPrimitive.Search>) {
  return (
    <div
      className={cn('flex h-9 items-center gap-2 border-b px-3', className)}
      data-slot="emoji-picker-search-wrapper"
    >
      <SearchIcon className="size-4 shrink-0 opacity-50" />
      <EmojiPickerPrimitive.Search
        className="outline-hidden placeholder:text-muted-foreground flex h-10 w-full rounded-md bg-transparent py-3 text-sm disabled:cursor-not-allowed disabled:opacity-50"
        data-slot="emoji-picker-search"
        {...props}
      />
    </div>
  )
}

function EmojiPickerRow({ children, ...props }: EmojiPickerListRowProps) {
  return (
    <div {...props} className="scroll-my-1 px-1" data-slot="emoji-picker-row">
      {children}
    </div>
  )
}

function EmojiPickerEmoji({
  emoji,
  className,
  ...props
}: EmojiPickerListEmojiProps) {
  return (
    <button
      {...props}
      type="button"
      className={cn(
        'data-[active]:bg-accent flex size-10 items-center justify-center rounded-sm text-2xl',
        className,
      )}
      data-slot="emoji-picker-emoji"
    >
      {emoji.emoji}
    </button>
  )
}

function EmojiPickerCategoryHeader({
  category,
  ...props
}: EmojiPickerListCategoryHeaderProps) {
  return (
    <div
      {...props}
      className="bg-popover text-muted-foreground px-3 pb-2 pt-3.5 text-xs leading-none"
      data-slot="emoji-picker-category-header"
    >
      {category.label}
    </div>
  )
}

function EmojiPickerContent({
  className,
  ...props
}: React.ComponentProps<typeof EmojiPickerPrimitive.Viewport>) {
  useLocale()
  return (
    <EmojiPickerPrimitive.Viewport
      className={cn('outline-hidden relative flex-1', className)}
      data-slot="emoji-picker-viewport"
      {...props}
    >
      <EmojiPickerPrimitive.Loading
        className="absolute inset-0 flex items-center justify-center text-muted-foreground"
        data-slot="emoji-picker-loading"
      >
        <LoaderIcon className="size-4 animate-spin" />
      </EmojiPickerPrimitive.Loading>
      <EmojiPickerPrimitive.Empty
        className="absolute inset-0 flex items-center justify-center text-sm text-muted-foreground"
        data-slot="emoji-picker-empty"
      >
        {t`No emoji found.`}
      </EmojiPickerPrimitive.Empty>
      <EmojiPickerPrimitive.List
        className="select-none pb-1"
        components={{
          Row: EmojiPickerRow,
          Emoji: EmojiPickerEmoji,
          CategoryHeader: EmojiPickerCategoryHeader,
        }}
        data-slot="emoji-picker-list"
      />
    </EmojiPickerPrimitive.Viewport>
  )
}

function PickerModeButton({
  active,
  children,
  onClick,
}: {
  active: boolean
  children: React.ReactNode
  onClick: () => void
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        'flex-1 rounded-md px-3 py-1.5 text-sm font-medium transition-colors',
        active
          ? 'bg-background text-foreground shadow-xs'
          : 'text-muted-foreground hover:text-foreground',
      )}
    >
      {children}
    </button>
  )
}

function StickerSetButton({
  active,
  children,
  onClick,
}: {
  active: boolean
  children: React.ReactNode
  onClick: () => void
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        'shrink-0 rounded-full border px-3 py-1 text-xs font-medium transition-colors',
        active
          ? 'border-primary bg-primary/10 text-primary'
          : 'border-border bg-background/70 text-muted-foreground hover:text-foreground',
      )}
    >
      {children}
    </button>
  )
}

function AnimatedEmojiItem({
  sticker,
  title,
  onSelect,
}: {
  sticker: ResolvedTelegramMedia
  title: string
  onSelect: (emoji: ResolvedTelegramMedia) => void
}) {
  const buttonRef = React.useRef<HTMLButtonElement>(null)
  const isVisible = useInView(buttonRef, {
    margin: '80px',
  })

  const emojiId = sticker.custom_emoji_id

  return (
    <button
      ref={buttonRef}
      type="button"
      disabled={!emojiId}
      onClick={() => {
        if (!emojiId) return
        onSelect(sticker)
      }}
      className="flex aspect-square items-center justify-center rounded-lg border border-border/70 bg-background/80 p-1.5 transition-transform transition-colors hover:border-primary/40 hover:bg-primary/5 enabled:hover:scale-[1.03] disabled:cursor-not-allowed disabled:opacity-50"
      title={title}
    >
      <TelegramMediaAsset
        media={sticker}
        className="size-full"
        title={title}
        active={Boolean(emojiId) && isVisible}
      />
    </button>
  )
}

function AnimatedEmojiGrid({
  setName,
  onCustomEmojiSelect,
}: {
  setName: string
  onCustomEmojiSelect?: (emoji: ResolvedTelegramMedia) => void
}) {
  useLocale()
  const { data, isLoading, error } = useQuery({
    queryKey: ['telegram-sticker-set', setName],
    enabled: Boolean(setName),
    staleTime: 5 * 60 * 1000,
    queryFn: async ({ signal }): Promise<StickerSetResponse> => {
      const {
        data: stickerSet,
        error: apiError,
        response,
      } = await api.GET('/v1/telegram/sticker-set/{set_name}', {
        params: { path: { set_name: setName } },
        signal,
      })
      if (!stickerSet) throw new ApiError(response.status, apiError)
      return stickerSet
    },
  })

  const stickers = (data?.stickers ?? [])
    .filter((sticker) => Boolean(sticker.custom_emoji_id))
    .map((sticker) => sticker as ResolvedTelegramMedia)

  if (error) {
    return (
      <div className="flex flex-1 items-center justify-center px-4 text-center text-sm text-muted-foreground">
        {t`Unable to load this emoji set.`}
      </div>
    )
  }

  if (isLoading) {
    return (
      <div className="grid grid-cols-6 gap-2 overflow-y-auto p-3">
        {Array.from({ length: 24 }).map((_, i) => (
          <div
            key={`skeleton-${String(i)}`}
            className="flex aspect-square items-center justify-center rounded-lg border border-border/70 bg-background/80 p-1.5"
          >
            <span className="size-full animate-pulse rounded-md bg-muted/70" />
          </div>
        ))}
      </div>
    )
  }

  if (stickers.length === 0) {
    return (
      <div className="flex flex-1 items-center justify-center px-4 text-center text-sm text-muted-foreground">
        {t`No animated emoji found in this set.`}
      </div>
    )
  }

  return (
    <div className="grid grid-cols-6 gap-2 overflow-y-auto p-3">
      {stickers.map((sticker) => {
        const title = sticker.emoji || data?.title || setName

        return (
          <AnimatedEmojiItem
            key={sticker.file_unique_id}
            sticker={sticker}
            title={title}
            onSelect={(emoji) => onCustomEmojiSelect?.(emoji)}
          />
        )
      })}
    </div>
  )
}

function EmojiPicker({
  className,
  onCustomEmojiSelect,
  ...props
}: EmojiPickerProps) {
  useLocale()
  const [mode, setMode] = React.useState<PickerMode>('normal')
  const [selectedSetName, setSelectedSetName] = React.useState(
    TELEGRAM_EMOJI_SETS[0]?.name ?? '',
  )

  return (
    <div
      className={cn(
        'bg-popover text-popover-foreground isolate flex h-full w-full flex-col overflow-hidden rounded-md',
        className,
      )}
      data-slot="emoji-picker"
    >
      <div className="border-b p-2">
        <div className="flex rounded-lg bg-muted/60 p-1">
          <PickerModeButton
            active={mode === 'normal'}
            onClick={() => setMode('normal')}
          >
            {t`Normal`}
          </PickerModeButton>
          <PickerModeButton
            active={mode === 'animated'}
            onClick={() => setMode('animated')}
          >
            {t`Animated`}
          </PickerModeButton>
        </div>
      </div>

      {mode === 'normal' ? (
        <EmojiPickerPrimitive.Root
          className="flex min-h-0 flex-1 flex-col"
          {...props}
        >
          <EmojiPickerSearch />
          <EmojiPickerContent />
        </EmojiPickerPrimitive.Root>
      ) : (
        <div className="flex min-h-0 flex-1 flex-col">
          <div className="border-b px-2 py-2">
            <div className="flex gap-2 overflow-x-auto pb-1">
              {TELEGRAM_EMOJI_SETS.map((emojiSet) => (
                <StickerSetButton
                  key={emojiSet.name}
                  active={emojiSet.name === selectedSetName}
                  onClick={() => setSelectedSetName(emojiSet.name)}
                >
                  {emojiSet.label}
                </StickerSetButton>
              ))}
            </div>
          </div>

          <AnimatedEmojiGrid
            setName={selectedSetName}
            onCustomEmojiSelect={onCustomEmojiSelect}
          />
        </div>
      )}
    </div>
  )
}

export { EmojiPicker }
