export function stripHtml(html: string): string {
  return html.replace(/<[^>]*>/g, '').trim()
}

export function countEmojis(htmlContent: string): number {
  if (!htmlContent) return 0

  const text = stripHtml(htmlContent)
  // Remove all whitespace
  const cleanText = text.replace(/\s/g, '')

  if (!cleanText) return 0

  try {
    const segmenter = new Intl.Segmenter('en', { granularity: 'grapheme' })
    const segments = [...segmenter.segment(cleanText)]

    // Regex to check if a grapheme cluster is an emoji
    // This matches most common emojis including those with skin tone modifiers
    const emojiRegex = /^(\p{Extended_Pictographic}|\p{Emoji_Presentation})/u

    const isAllEmojis = segments.every((seg) => emojiRegex.test(seg.segment))

    return isAllEmojis ? segments.length : 0
  } catch (e) {
    // Fallback or environment without Intl.Segmenter support
    console.error('Intl.Segmenter not supported', e)
    return 0
  }
}
