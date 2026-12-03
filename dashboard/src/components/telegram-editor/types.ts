export type ButtonStyle = 'none' | 'primary' | 'success' | 'danger'

export interface MessageButton {
  id: string
  text: string
  type: ButtonType
  value: string
  isSameRow: boolean
  style?: ButtonStyle
}

export type ButtonType =
  | 'btnurl'
  | 'btnnote'
  | 'btnrules'
  | 'delmsg'
  | 'btnconnect'
  | 'btnwelcomesecurity'
  | 'btnsophieurl'
