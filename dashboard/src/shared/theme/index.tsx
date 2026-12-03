import {
  createContext,
  useContext,
  useEffect,
  useSyncExternalStore,
} from 'react'
import type { ReactNode } from 'react'
import { localPreference } from '@/shared/storage/local'

export type Theme = 'light' | 'dark' | 'system'

interface ThemeState {
  theme: Theme
  resolvedTheme: Exclude<Theme, 'system'>
  setTheme: (theme: Theme) => void
}

const preference = localPreference('vite-ui-theme')
const ThemeContext = createContext<ThemeState | null>(null)
const themeEvent = 'sophie-theme-change'

function subscribe(onChange: () => void): () => void {
  window.addEventListener(themeEvent, onChange)
  return () => window.removeEventListener(themeEvent, onChange)
}

function readTheme(): Theme {
  const saved = preference.get()
  return saved === 'light' || saved === 'dark' ? saved : 'system'
}

function subscribeToSystem(onChange: () => void): () => void {
  const media = window.matchMedia('(prefers-color-scheme: dark)')
  media.addEventListener('change', onChange)
  return () => media.removeEventListener('change', onChange)
}

let selectedTheme: Theme | undefined

function currentTheme(): Theme {
  return selectedTheme ?? readTheme()
}

function setTheme(theme: Theme): void {
  selectedTheme = theme
  preference.set(theme)
  window.dispatchEvent(new Event(themeEvent))
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const theme = useSyncExternalStore(
    subscribe,
    currentTheme,
    () => 'system' as const,
  )
  const isSystemDark = useSyncExternalStore(
    subscribeToSystem,
    () => window.matchMedia('(prefers-color-scheme: dark)').matches,
    () => false,
  )
  const resolvedTheme =
    theme === 'system' ? (isSystemDark ? 'dark' : 'light') : theme

  useEffect(() => {
    document.documentElement.classList.toggle('dark', resolvedTheme === 'dark')
  }, [resolvedTheme])

  return (
    <ThemeContext.Provider value={{ theme, resolvedTheme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme(): ThemeState {
  const theme = useContext(ThemeContext)
  if (!theme) throw new Error('useTheme requires ThemeProvider')
  return theme
}
