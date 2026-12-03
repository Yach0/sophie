import { StartClient } from '@tanstack/react-start/client'
import * as Sentry from '@sentry/react'
import { init } from '@tma.js/sdk'
import { isTMA } from '@tma.js/sdk-react'
import { StrictMode } from 'react'
import { hydrateRoot } from 'react-dom/client'
import { settings } from '@/lib/settings'

if (settings.sentry.enabled) {
  Sentry.init({
    dsn: settings.sentry.dsn,
    environment: settings.sentry.environment,
    release: settings.sentry.release,
    tracesSampleRate: settings.sentry.tracesSampleRate,
  })
}

try {
  if (isTMA()) {
    init()
  }
} catch {
  // Telegram SDK detection can throw outside Telegram clients.
}

if (import.meta.env.DEV) {
  import('react-grab')
}

hydrateRoot(
  document,
  <StrictMode>
    <Sentry.ErrorBoundary
      fallback={
        <div className="flex min-h-screen items-center justify-center">
          <div className="text-lg">Something went wrong.</div>
        </div>
      }
    >
      <StartClient />
    </Sentry.ErrorBoundary>
  </StrictMode>,
)
