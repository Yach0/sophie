import { act } from '@testing-library/react'
import { hydrateRoot } from 'react-dom/client'
import { renderToString } from 'react-dom/server'
import { afterEach, expect, it, vi } from 'vitest'
import { TMAProvider, useTMA } from '@/shared/tma'
import { ThemeProvider, useTheme } from './index'

vi.mock('@/shared/tma/environment', () => ({
  outsideTelegram: { isTma: false },
  getTMAEnvironment: () => Promise.resolve({ isTma: true, initData: 'demo' }),
}))

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
  document.documentElement.classList.remove('dark')
})

it('hydrates the server defaults and applies browser theme and Telegram state afterward', async () => {
  vi.stubGlobal('matchMedia', () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }))
  localStorage.setItem('vite-ui-theme', 'dark')

  function Status() {
    const { theme } = useTheme()
    const { isTma } = useTMA()
    return (
      <p>
        {theme}/{isTma ? 'telegram' : 'browser'}
      </p>
    )
  }

  const page = (
    <ThemeProvider>
      <TMAProvider>
        <Status />
      </TMAProvider>
    </ThemeProvider>
  )
  const container = document.createElement('div')
  container.innerHTML = renderToString(page)
  document.body.append(container)
  expect(container.textContent).toBe('system/browser')
  const onRecoverableError = vi.fn()
  const root = hydrateRoot(container, page, { onRecoverableError })
  try {
    await act(() => Promise.resolve())
    expect(container.textContent).toBe('dark/telegram')
    expect(onRecoverableError).not.toHaveBeenCalled()
    expect(document.documentElement.classList.contains('dark')).toBe(true)
  } finally {
    await act(() => root.unmount())
    container.remove()
  }
})
