export type ShortcutId =
  | 'bold'
  | 'italic'
  | 'underline'
  | 'strike'
  | 'code'
  | 'codeBlock'
  | 'blockquote'
  | 'spoiler'
  | 'link'

const SHORTCUTS: Record<ShortcutId, string> = {
  bold: 'Mod-b',
  italic: 'Mod-i',
  underline: 'Mod-u',
  strike: 'Mod-Shift-x',
  code: 'Mod-e',
  codeBlock: 'Mod-Alt-c',
  blockquote: 'Mod-Shift-b',
  spoiler: 'Mod-Shift-s',
  link: 'Mod-k',
}

function formatKeyName(name: string) {
  switch (name.toLowerCase()) {
    case 'mod':
      return 'Ctrl/Cmd'
    case 'shift':
      return 'Shift'
    case 'alt':
      return 'Alt'
    default:
      return name.toUpperCase()
  }
}

function formatShortcutKeys(combo: string) {
  return combo
    .split('-')
    .map((part) => formatKeyName(part))
    .join('+')
}

export function getShortcut(id: ShortcutId): string {
  return SHORTCUTS[id]
}

export function shortcutTitle(id: ShortcutId, label: string): string {
  const combo = getShortcut(id)
  return `${label} (${formatShortcutKeys(combo)})`
}

export function shortcutHint(id: ShortcutId): string {
  return formatShortcutKeys(getShortcut(id))
}
