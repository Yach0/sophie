export type ButtonStyle = 'none' | 'primary' | 'success' | 'danger'

export interface MessageButton {
  id: string
  text: string
  type: ButtonType
  value: string
  isSameRow: boolean
  style?: ButtonStyle
}

export const BUTTON_STYLES: Array<{
  style: ButtonStyle
  label: string
  colorClass: string
}> = [
  { style: 'none', label: 'Default', colorClass: 'bg-muted-foreground/30' },
  { style: 'primary', label: 'Primary', colorClass: 'bg-primary' },
  { style: 'success', label: 'Success', colorClass: 'bg-green-500' },
  { style: 'danger', label: 'Danger', colorClass: 'bg-destructive' },
]

export type ButtonType =
  | 'btnurl'
  | 'btnnote'
  | 'btnrules'
  | 'delmsg'
  | 'btnconnect'
  | 'btnwelcomesecurity'
  | 'btnsophieurl'

export const BUTTON_TYPES: Array<{
  type: ButtonType
  label: string
  hasValue: boolean
  placeholder?: string
}> = [
  {
    type: 'btnurl',
    label: 'URL button',
    hasValue: true,
    placeholder: 'https://example.com',
  },
  {
    type: 'btnnote',
    label: 'Note button',
    hasValue: true,
    placeholder: 'note_name',
  },
  { type: 'btnrules', label: 'Rules button', hasValue: false },
  { type: 'delmsg', label: 'Delete message button', hasValue: false },
  { type: 'btnconnect', label: 'Connect button', hasValue: false },
  { type: 'btnwelcomesecurity', label: 'Captcha button', hasValue: false },
  { type: 'btnsophieurl', label: 'Sophie DM button', hasValue: false },
]
