import {
  HeadContent,
  useRouter,
  Link,
  Scripts,
  createRootRouteWithContext,
} from '@tanstack/react-router'
import { createIsomorphicFn } from '@tanstack/react-start'
import type { QueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import type { ReactNode } from 'react'
import { t } from 'ttag'
import { AppProviders } from '@/components/app-providers'
import { useLocale } from '@/shared/i18n'
import appCss from '@/styles.css?url'

const readSentryConfig = createIsomorphicFn().server(() => {
  const dsn = process.env.SENTRY_DSN
  return dsn ? { dsn, environment: process.env.SENTRY_ENVIRONMENT } : undefined
})

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()(
  {
    loader: () => readSentryConfig(),
    staleTime: Infinity,
    head: () => ({
      meta: [
        { charSet: 'utf-8' },
        { name: 'viewport', content: 'width=device-width, initial-scale=1.0' },
        { title: 'SophieHub' },
      ],
      links: [
        { rel: 'icon', href: '/favicon.ico' },
        { rel: 'stylesheet', href: appCss },
      ],
    }),
    notFoundComponent: NotFound,
    errorComponent: RootError,
    shellComponent: RootDocument,
  },
)

function NotFound() {
  useLocale()
  return (
    <main className="grid min-h-screen place-content-center gap-4 p-6 text-center">
      <h1 className="text-2xl font-semibold">{t`Page not found`}</h1>
      <Link
        to="/"
        search={{ pick: true }}
        className="text-primary underline"
      >{t`Go to the chat picker`}</Link>
    </main>
  )
}

function RootError() {
  useLocale()
  const router = useRouter()
  return (
    <main className="grid min-h-screen place-content-center gap-4 p-6 text-center">
      <h1 className="text-xl font-semibold">{t`SophieHub could not load this page.`}</h1>
      <button
        type="button"
        className="text-primary underline"
        onClick={() => void router.invalidate()}
      >{t`Try again`}</button>
    </main>
  )
}

function RootDocument({ children }: { children: ReactNode }) {
  const { queryClient } = Route.useRouteContext()
  const sentry = Route.useLoaderData()

  useEffect(() => {
    if (sentry)
      void import('@sentry/react').then(({ getClient, init }) => {
        if (!getClient()) init(sentry)
      })
  }, [sentry])

  return (
    <html lang="en">
      <head>
        <HeadContent />
      </head>
      <body>
        <AppProviders queryClient={queryClient}>{children}</AppProviders>
        <Scripts />
      </body>
    </html>
  )
}
