import {
  HeadContent,
  Navigate,
  Outlet,
  Scripts,
  createRootRouteWithContext,
  useLocation,
} from '@tanstack/react-router'
import type { QueryClient } from '@tanstack/react-query'
import { AppProviders } from '@/components/app-providers'
import { getAuthRedirectPath, useAuth } from '@/lib/auth-context'
import { isTelegramMiniApp } from '@/lib/telegram-mini-app'
import appCss from '@/styles.css?url'

export const Route = createRootRouteWithContext<{
  queryClient: QueryClient
}>()({
  component: RootComponent,
  head: () => ({
    meta: [
      { charSet: 'utf-8' },
      { name: 'viewport', content: 'width=device-width, initial-scale=1.0' },
      { title: 'SophieHub' },
    ],
    links: [
      { rel: 'icon', type: 'image/svg+xml', href: '/logo.svg' },
      { rel: 'stylesheet', href: appCss },
    ],
  }),
  notFoundComponent: NotFound,
  shellComponent: RootDocument,
})

function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4">
      <h1 className="text-4xl font-bold">404</h1>
      <p className="text-muted-foreground">Page not found</p>
      <a href="/" className="text-primary underline hover:no-underline">
        Go back home
      </a>
    </div>
  )
}

function AuthGuard({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth()
  const location = useLocation()
  const nextPath = getAuthRedirectPath({
    isAuthenticated,
    isLoading,
    pathname: location.pathname,
    telegramMiniApp: isTelegramMiniApp,
  })

  if (nextPath === 'loading') {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="text-lg">Authenticating...</div>
      </div>
    )
  }

  if (nextPath) {
    return <Navigate to={nextPath} />
  }

  return <>{children}</>
}

function RootComponent() {
  return (
    <AppProviders>
      <AuthGuard>
        <Outlet />
      </AuthGuard>
    </AppProviders>
  )
}

function RootDocument({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <HeadContent />
      </head>
      <body>
        {children}
        <Scripts />
      </body>
    </html>
  )
}
