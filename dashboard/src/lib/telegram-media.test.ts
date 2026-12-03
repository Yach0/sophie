import { describe, expect, it } from 'vitest'
import {
  createFallbackStickerMedia,
  extractCustomEmojiIds,
  getTelegramMediaAssetUrl,
  normalizeResolvedMedia,
} from './telegram-media'

describe('telegram-media', () => {
  describe('extractCustomEmojiIds', () => {
    it('extracts deduplicated custom emoji ids from html', () => {
      const html =
        '<p><tg-emoji emoji-id="1">😀</tg-emoji><tg-emoji emoji-id="2">😎</tg-emoji><tg-emoji emoji-id="1">😀</tg-emoji></p>'

      expect(extractCustomEmojiIds(html)).toEqual(['1', '2'])
    })

    it('returns an empty list when no custom emojis are present', () => {
      expect(extractCustomEmojiIds('<p>Hello</p>')).toEqual([])
    })

    it('supports legacy emoji_id attributes', () => {
      expect(
        extractCustomEmojiIds('<tg-emoji emoji_id="42">🦊</tg-emoji>'),
      ).toEqual(['42'])
    })
  })

  describe('normalizeResolvedMedia', () => {
    it('returns an empty object when resolved media is missing', () => {
      expect(normalizeResolvedMedia(undefined)).toEqual({})
    })
  })

  describe('getTelegramMediaAssetUrl', () => {
    it('builds the media proxy url from a file id when asset_url is absent', () => {
      expect(
        getTelegramMediaAssetUrl({
          kind: 'custom_emoji',
          telegram_type: 'custom_emoji',
          file_id: 'abc/123',
          file_unique_id: 'u1',
          width: 100,
          height: 100,
          is_animated: false,
          is_video: false,
          needs_repainting: false,
          format: 'webp',
        }),
      ).toContain('/telegram/media/proxy/abc%2F123')
    })
  })

  describe('createFallbackStickerMedia', () => {
    it('creates proxyable sticker metadata from a file id', () => {
      expect(createFallbackStickerMedia('sticker-file-id')).toEqual({
        kind: 'sticker',
        telegram_type: 'regular',
        file_id: 'sticker-file-id',
        file_unique_id: 'sticker-file-id',
        width: 512,
        height: 512,
        is_animated: false,
        is_video: false,
        needs_repainting: false,
        format: 'unknown',
      })
    })

    it('returns null when the file id is missing', () => {
      expect(createFallbackStickerMedia(null)).toBeNull()
    })
  })
})
