import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { cleanup, fireEvent, render, within } from '@testing-library/react'
import { Editor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import { addLocale, t, useLocale as selectCatalog } from 'ttag'
import { afterEach, expect, it, vi } from 'vitest'
import { ButtonsEditor } from '@/components/telegram-editor/buttons-editor'
import { Toolbar } from '@/components/telegram-editor/toolbar'
import { I18nProvider, useLocale } from './index'

vi.mock('./catalogs', () => ({
  SUPPORTED_LOCALES: ['en', 'de'],
  activateLocale: (locale: string) => {
    if (locale === 'de') {
      addLocale(locale, {
        charset: 'utf-8',
        headers: { language: 'de' },
        translations: {
          '': {
            Settings: { msgid: 'Settings', msgstr: ['Einstellungen'] },
            Bold: { msgid: 'Bold', msgstr: ['Fett'] },
            'Add Button': {
              msgid: 'Add Button',
              msgstr: ['Schaltfläche hinzufügen'],
            },
            'URL button': { msgid: 'URL button', msgstr: ['URL-Schaltfläche'] },
          },
        },
      })
    }
    selectCatalog(locale)
  },
}))

afterEach(() => {
  cleanup()
  localStorage.clear()
})

it('translates immediately when a user selects a catalog and persists the locale', () => {
  function Settings() {
    const { locale, setLocale } = useLocale()
    return (
      <button
        type="button"
        onClick={() => setLocale(locale === 'en' ? 'de' : 'en')}
      >{t`Settings`}</button>
    )
  }
  const view = render(
    <I18nProvider>
      <Settings />
    </I18nProvider>,
  )
  const element = within(view.container)

  fireEvent.click(element.getByRole('button', { name: 'Settings' }))
  expect(element.getByRole('button', { name: 'Einstellungen' })).toBeTruthy()
  expect(localStorage.getItem('sophie:locale')).toBe('de')
  expect(document.documentElement.lang).toBe('de')
  fireEvent.click(element.getByRole('button', { name: 'Einstellungen' }))
  expect(element.getByRole('button', { name: 'Settings' })).toBeTruthy()
})

it('updates the Telegram toolbar and button editor when the locale changes', () => {
  function LanguageSelector() {
    const { setLocale } = useLocale()
    return (
      <button type="button" onClick={() => setLocale('de')}>
        Deutsch
      </button>
    )
  }
  const editor = new Editor({ extensions: [StarterKit] })
  try {
    const view = render(
      <I18nProvider>
        <LanguageSelector />
        <Toolbar editor={editor} />
        <ButtonsEditor
          buttons={[
            {
              id: 'one',
              type: 'btnurl',
              text: '',
              value: '',
              isSameRow: false,
            },
          ]}
          onChange={() => {}}
        />
      </I18nProvider>,
    )
    const element = within(view.container)
    expect(element.getByTitle(/^Bold /)).toBeTruthy()
    expect(element.getByRole('button', { name: 'Add Button' })).toBeTruthy()
    fireEvent.click(element.getByRole('button', { name: 'Deutsch' }))
    expect(element.getByTitle(/^Fett /)).toBeTruthy()
    expect(
      element.getByRole('button', { name: 'Schaltfläche hinzufügen' }),
    ).toBeTruthy()
    expect(element.getByText('URL-Schaltfläche')).toBeTruthy()
  } finally {
    editor.destroy()
  }
})

it('extracts TSX translations into a deterministic gettext template', () => {
  const temp = mkdtempSync(join(tmpdir(), 'sophie-pot-'))
  try {
    const target = join(temp, 'dashboard.pot')
    execFileSync('bun', ['run', 'i18n:extract', target])
    const pot = readFileSync(target, 'utf8')
    expect(pot).toContain('Content-Type: text/plain; charset=utf-8')
    expect(pot).toContain('msgid "Workspace navigation"\nmsgstr ""')
    expect(pot).toContain('msgid "Enter your operator token."\nmsgstr ""')
    expect(pot).toContain('msgid "Toggle Collapsible Quote"\nmsgstr ""')
    expect(pot).toContain('msgid "Add Button"\nmsgstr ""')
    expect(pot).toBe(readFileSync('locales/dashboard.pot', 'utf8'))
  } finally {
    rmSync(temp, { recursive: true, force: true })
  }
}, 20_000)
