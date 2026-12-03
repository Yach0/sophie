import { t } from 'ttag'
import { useLocale } from '@/shared/i18n'
import { TelegramTgsPlayer } from './tgs-player'
import type { ResolvedTelegramMedia } from '@/lib/telegram-media'
import { getTelegramMediaAssetUrl } from '@/lib/telegram-media'
import { cn } from '@/lib/utils'

interface TelegramMediaAssetProps {
  media: ResolvedTelegramMedia
  inline?: boolean
  className?: string
  title?: string
  /** Controls whether the TGS animation is active (playing) or destroyed. */
  active?: boolean
  /** Called when the TGS animation finishes loading and is ready to play. */
  onLoaded?: () => void
}

export function TelegramMediaAsset({
  media,
  inline = false,
  className,
  title,
  active,
  onLoaded,
}: TelegramMediaAssetProps) {
  useLocale()
  const label = title || media.emoji || media.set_name || t`Telegram media`
  const assetUrl = getTelegramMediaAssetUrl(media)
  const sharedClassName = inline
    ? 'inline-block size-[1.35em] align-[-0.2em] shrink-0'
    : 'block h-auto w-full max-w-[220px]'

  if (!assetUrl) {
    return inline ? <span title={label}>{media.emoji || '�'}</span> : null
  }

  if (media.format === 'tgs' || media.is_animated) {
    return (
      <TelegramTgsPlayer
        assetUrl={assetUrl}
        title={label}
        className={cn(sharedClassName, className)}
        active={active}
        onLoaded={onLoaded}
      />
    )
  }

  if (media.format === 'webm' || media.is_video) {
    return (
      <video
        src={assetUrl}
        aria-label={label}
        autoPlay
        loop
        muted
        playsInline
        className={cn(sharedClassName, className)}
        title={label}
      />
    )
  }

  return (
    <img
      src={assetUrl}
      alt={label}
      className={cn(sharedClassName, className)}
      title={label}
      loading="lazy"
    />
  )
}
