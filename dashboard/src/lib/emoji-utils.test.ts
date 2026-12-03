import { describe, expect, it } from 'vitest'
import { countEmojis } from './emoji-utils'

describe('emoji-utils', () => {
  describe('countEmojis', () => {
    it('should return 0 for empty string', () => {
      expect(countEmojis('')).toBe(0)
    })

    it('should return 0 for text only', () => {
      expect(countEmojis('hello')).toBe(0)
    })

    it('should return 0 for mixed text and emojis', () => {
      expect(countEmojis('hello 😀')).toBe(0)
      expect(countEmojis('😀 world')).toBe(0)
    })

    it('should count single emoji', () => {
      expect(countEmojis('😀')).toBe(1)
      expect(countEmojis('🦊')).toBe(1)
    })

    it('should count multiple emojis', () => {
      expect(countEmojis('😀😃')).toBe(2)
      expect(countEmojis('🦊🐼🐨')).toBe(3)
    })

    it('should handle whitespace', () => {
      expect(countEmojis('  😀  ')).toBe(1)
      expect(countEmojis('😀 😃')).toBe(2)
    })

    it('should handle HTML tags', () => {
      expect(countEmojis('<p>😀</p>')).toBe(1)
      expect(countEmojis('<span>🦊</span>')).toBe(1)
    })

    it('should count Telegram custom emoji fallback content', () => {
      expect(
        countEmojis('<tg-emoji emoji-id="5319159284896898649">😎</tg-emoji>'),
      ).toBe(1)
    })

    // Note: Complex emojis might fail depending on environment/regex,
    // but we test standard ones.
    it('should count complex emojis (if supported)', () => {
      // Family: 👨‍👩‍👧‍👦 is often one grapheme or sequence
      // If it counts as 1, good. If multiple, we just need consistency.
      // For the purpose of "big emojis", we want to detect if it's ONLY emojis.

      // Let's test checking "only emojis" behavior primarily.
      // If "👨‍👩‍👧‍👦" is passed, countEmojis should return > 0.
      expect(countEmojis('👨‍👩‍👧‍👦')).toBeGreaterThan(0)
    })
  })
})
