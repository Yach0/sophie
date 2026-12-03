import {
  createContext,
  useContext,
  useEffect,
  useSyncExternalStore,
} from 'react'
import type { ReactNode } from 'react'
import { localPreference } from '@/shared/storage/local'
import { activateLocale, SUPPORTED_LOCALES } from './catalogs'

export { SUPPORTED_LOCALES } from './catalogs'

const localePreference = localPreference('sophie:locale')
const LocaleContext = createContext('en')
const listeners = new Set<() => void>()
let selectedLocale = 'en'

function subscribe(listener: () => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

function changeLocale(locale: string): void {
  if (
    typeof window === 'undefined' ||
    locale === selectedLocale ||
    !SUPPORTED_LOCALES.includes(locale)
  )
    return
  activateLocale(locale)
  selectedLocale = locale
  localePreference.set(locale)
  for (const listener of listeners) listener()
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const locale = useSyncExternalStore(
    subscribe,
    () => selectedLocale,
    () => 'en',
  )

  useEffect(() => {
    const stored = localePreference.get()
    if (stored) changeLocale(stored)
  }, [])

  useEffect(() => {
    document.documentElement.lang = locale.replaceAll('_', '-')
  }, [locale])

  return (
    <LocaleContext.Provider value={locale}>{children}</LocaleContext.Provider>
  )
}

export function useLocale() {
  const locale = useContext(LocaleContext)
  return { locale, setLocale: changeLocale }
}
