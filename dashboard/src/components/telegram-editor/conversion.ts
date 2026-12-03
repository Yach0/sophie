import * as React from 'react'

import type { ButtonStyle, ButtonType, MessageButton } from './types'
import type { components } from '@/lib/api-schema'
import { createId } from '@/lib/create-id'

type ApiButton = components['schemas']['Button']
type ApiButtonAction = ApiButton['action']

// Map API action types to editor button types
function mapApiActionToButtonType(action: string): ButtonType {
  const mapping: Record<string, ButtonType> = {
    url: 'btnurl',
    note: 'btnnote',
    rules: 'btnrules',
    delmsg: 'delmsg',
    connect: 'btnconnect',
    captcha: 'btnwelcomesecurity',
    sophiedm: 'btnsophieurl',
  }
  return mapping[action] || 'btnurl'
}

// Map editor button types to API action types
function mapButtonTypeToApiAction(type: ButtonType): ApiButtonAction {
  const mapping: Record<ButtonType, ApiButtonAction> = {
    btnurl: 'url',
    btnnote: 'note',
    btnrules: 'rules',
    delmsg: 'delmsg',
    btnconnect: 'connect',
    btnwelcomesecurity: 'captcha',
    btnsophieurl: 'sophiedm',
  }
  return mapping[type]
}

function mapApiStyleToButtonStyle(style: unknown): ButtonStyle {
  if (style === 'primary' || style === 'success' || style === 'danger') {
    return style
  }

  return 'none'
}

function mapButtonStyleToApiStyle(
  style?: ButtonStyle,
): ApiButton['style'] | null {
  if (!style || style === 'none') {
    return null
  }

  return style
}

function normalizeParagraphs(html: string): string {
  return html
    .replace(/<p(\s[^>]*)?>/gi, '')
    .replace(/<\/p>/gi, '\n')
    .replace(/<br\s*\/?>/gi, '\n')
}

function normalizeBlockquotes(html: string): string {
  const withCollapsible = html
    .replace(
      /<blockquote([^>]*)data-collapsible="true"([^>]*)>/gi,
      (_match, before, after) => {
        const attrs = `${before} ${after}`.replace(/\s+/g, ' ').trim()
        const suffix = attrs ? ` ${attrs}` : ''
        return `<blockquote${suffix} collapsible>`
      },
    )
    .replace(
      /<blockquote([^>]*)collapsible="false"([^>]*)>/gi,
      (_match, before, after) => {
        const attrs = `${before} ${after}`.replace(/\s+/g, ' ').trim()
        const suffix = attrs ? ` ${attrs}` : ''
        return `<blockquote${suffix}>`
      },
    )

  return withCollapsible.replace(
    /<blockquote([^>]*)>([\s\S]*?)<\/blockquote>/gi,
    (_match, attrs, body) => {
      const cleanAttrs = attrs.replace(/\s+/g, ' ').trim()
      const prefix = cleanAttrs ? ` ${cleanAttrs}` : ''
      const inner = body.trim()
      return `<blockquote${prefix}>${inner}</blockquote>`
    },
  )
}

function collapseWhitespace(value: string): string {
  return value.replace(/^\n+|\n+$/g, '').trim()
}

export function htmlToTelegram(html: string): string {
  if (!html) return ''

  const normalized = collapseWhitespace(
    normalizeBlockquotes(normalizeParagraphs(html)),
  )

  return normalized
}

export function telegramToHtml(telegramHtml: string): string {
  if (!telegramHtml) return ''

  return telegramHtml
    .split('\n')
    .map((line) => (line.trim() === '' ? '<p></p>' : `<p>${line}</p>`))
    .join('')
    .replace(
      /<blockquote([^>]*)collapsible([^>]*)>/gi,
      '<blockquote data-collapsible="true"$1$2>',
    )
}

export function apiButtonsToEditor(
  apiButtons: Array<Array<ApiButton>>,
): Array<MessageButton> {
  const editorButtons: Array<MessageButton> = []

  for (const row of apiButtons) {
    for (let btnIndex = 0; btnIndex < row.length; btnIndex++) {
      const btn = row[btnIndex]!
      editorButtons.push({
        id: createId(),
        text: btn.text,
        type: mapApiActionToButtonType(btn.action),
        value:
          typeof btn.data === 'string' ? btn.data : JSON.stringify(btn.data),
        isSameRow: btnIndex > 0,
        style: mapApiStyleToButtonStyle(btn.style),
      })
    }
  }

  return editorButtons
}

export function editorButtonsToApi(
  editorButtons: Array<MessageButton>,
): Array<Array<ApiButton>> {
  const apiButtons: Array<Array<ApiButton>> = []

  for (const btn of editorButtons) {
    const apiBtn = {
      text: btn.text,
      action: mapButtonTypeToApiAction(btn.type),
      data: btn.value,
      style: mapButtonStyleToApiStyle(btn.style),
    }

    if (btn.isSameRow && apiButtons.length > 0) {
      apiButtons[apiButtons.length - 1]!.push(apiBtn)
    } else {
      apiButtons.push([apiBtn])
    }
  }

  return apiButtons
}

export function useTelegramEditor(
  defaultValue = '',
  initialButtons: Array<Array<ApiButton>> = [],
) {
  const [html, setHtml] = React.useState(defaultValue)
  const [buttons, setButtons] = React.useState<Array<MessageButton>>(() =>
    apiButtonsToEditor(initialButtons),
  )

  const getTelegramHTML = React.useCallback(() => htmlToTelegram(html), [html])

  return {
    html,
    setHtml,
    buttons,
    setButtons,
    getTelegramHTML,
  }
}

export function useTelegramEditorState(
  initialValue = '',
  initialButtons: Array<Array<ApiButton>> = [],
) {
  const [value, setValue] = React.useState(initialValue)
  const [buttons, setButtons] = React.useState<Array<MessageButton>>(() =>
    apiButtonsToEditor(initialButtons),
  )

  const telegramValue = React.useMemo(() => htmlToTelegram(value), [value])

  return { value, setValue, buttons, setButtons, telegramValue }
}
