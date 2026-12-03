import { QueryClientProvider } from '@tanstack/react-query'
import type { QueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useEffect } from 'react'
import type { ReactNode } from 'react'
import { Toaster } from '@/components/ui/sonner'
import { removeObsoleteCredentials } from '@/features/auth/credential-cleanup'
import { I18nProvider } from '@/shared/i18n'
import { ThemeProvider } from '@/shared/theme'
import { TMAProvider, useTMA } from '@/shared/tma'

const Devtools = import.meta.env.DEV
  ? lazy(() => import('./app-devtools'))
  : null

const LazyTMAHeaderColor = lazy(() =>
  import('@/components/tma/t-m-a-header-color').then(({ TMAHeaderColor }) => ({
    default: TMAHeaderColor,
  })),
)
const LazyTMAViewport = lazy(() =>
  import('@/components/tma/t-m-a-viewport').then(({ TMAViewport }) => ({
    default: TMAViewport,
  })),
)

function MiniAppAppearance() {
  const { isTma } = useTMA()
  if (!isTma) return null
  return (
    <Suspense fallback={null}>
      <LazyTMAHeaderColor />
      <LazyTMAViewport />
    </Suspense>
  )
}

export function AppProviders({
  queryClient,
  children,
}: {
  queryClient: QueryClient
  children: ReactNode
}) {
  useEffect(removeObsoleteCredentials, [])

  return (
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <ThemeProvider>
          <TMAProvider>
            <MiniAppAppearance />
            {children}
            <Toaster />
            {Devtools && (
              <Suspense fallback={null}>
                <Devtools />
              </Suspense>
            )}
          </TMAProvider>
        </ThemeProvider>
      </I18nProvider>
    </QueryClientProvider>
  )
}
