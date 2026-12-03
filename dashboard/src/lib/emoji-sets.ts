export interface EmojiSetDefinition {
  name: string
  label: string
}

export const TELEGRAM_EMOJI_SETS: Array<EmojiSetDefinition> = [
  { name: 'RestrictedEmoji', label: 'RestrictedEmoji' },
  { name: 'NewsEmoji', label: 'NewsEmoji' },
]
