import type { Readable } from 'openapi-typescript-helpers'
import type { components } from '@/lib/api-schema'
import { resolveMediaUrl } from '@/shared/api/media'

export type ResolvedTelegramMedia = components['schemas']['ResolvedMedia'] & {
  asset_url?: string | null
  thumbnail_url?: string | null
}

export type ResolvedTelegramMediaMap = Record<string, ResolvedTelegramMedia>

export type NoteResponse = Readable<components['schemas']['NoteResponse']>

export type NoteWithResolvedMedia = Omit<NoteResponse, 'resolved_media'> & {
  resolved_media?: ResolvedTelegramMediaMap
}

export type TelegramMediaType = components['schemas']['ContentType']

const TG_EMOJI_ID_REGEX = /<tg-emoji\b[^>]*emoji[-_]id=(['"])([^'"]+)\1[^>]*>/gi

export function extractCustomEmojiIds(html?: string | null): Array<string> {
  if (!html) return []

  const ids = new Set<string>()

  for (const match of html.matchAll(TG_EMOJI_ID_REGEX)) {
    const emojiId = match[2]?.trim()
    if (emojiId) {
      ids.add(emojiId)
    }
  }

  return [...ids]
}

export function normalizeResolvedMedia(
  resolvedMedia?: ResolvedTelegramMediaMap | null,
): ResolvedTelegramMediaMap {
  return resolvedMedia ?? {}
}

export function createFallbackStickerMedia(
  fileId?: string | null,
): ResolvedTelegramMedia | null {
  if (!fileId) {
    return null
  }

  return {
    kind: 'sticker',
    telegram_type: 'regular',
    file_id: fileId,
    file_unique_id: fileId,
    width: 512,
    height: 512,
    is_animated: false,
    is_video: false,
    needs_repainting: false,
    format: 'unknown',
  }
}

export function resolveStickerMedia(
  stickerFileId: string | null | undefined,
  resolvedMedia?: ResolvedTelegramMediaMap | null,
): ResolvedTelegramMedia | null {
  if (!stickerFileId) {
    return null
  }

  return (
    resolvedMedia?.[stickerFileId] || createFallbackStickerMedia(stickerFileId)
  )
}

export function createFallbackMedia(
  fileId: string | null | undefined,
  type: TelegramMediaType | null | undefined,
): ResolvedTelegramMedia | null {
  if (!fileId || !type) {
    return null
  }

  if (type === 'sticker') {
    return createFallbackStickerMedia(fileId)
  }

  return null
}

export function resolveTelegramMedia(
  fileId: string | null | undefined,
  type: TelegramMediaType | null | undefined,
  resolvedMedia?: ResolvedTelegramMediaMap | null,
): ResolvedTelegramMedia | null {
  if (!fileId) {
    return null
  }

  return resolvedMedia?.[fileId] || createFallbackMedia(fileId, type)
}

export function getTelegramFileProxyUrl(fileId: string | null | undefined) {
  if (!fileId) {
    return null
  }

  return resolveMediaUrl(
    `/v1/telegram/media/proxy/${encodeURIComponent(fileId)}`,
  )
}

export function getTelegramMediaAssetUrl(
  media: ResolvedTelegramMedia,
): string | null {
  if (media.asset_url) {
    return resolveMediaUrl(media.asset_url)
  }

  if (!media.file_id) {
    return null
  }

  return getTelegramFileProxyUrl(media.file_id)
}
