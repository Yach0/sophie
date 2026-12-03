import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from '@tanstack/react-router'
import * as Sentry from '@sentry/react'
import { init } from '@tma.js/sdk'
import { isTMA } from '@tma.js/sdk-react'
import { getRouter } from './router'
import { settings } from '@/lib/settings'
import './styles.css'

if (settings.sentry.enabled) {
  Sentry.init({
    dsn: settings.sentry.dsn,
    environment: settings.sentry.environment,
    release: settings.sentry.release,
    tracesSampleRate: settings.sentry.tracesSampleRate,
  })
}

// Initialize Telegram Mini App SDK
if (isTMA()) {
  init()
}

// Initialize React Grab in development
if (import.meta.env.DEV) {
  import('react-grab')
}

const router = getRouter()

// Render the app
const rootElement = document.getElementById('root')
if (!rootElement) {
  throw new Error('Root element not found')
}

if (!rootElement.innerHTML) {
  const root = createRoot(rootElement)
  root.render(
    <StrictMode>
      <Sentry.ErrorBoundary
        fallback={
          <div className="flex min-h-screen items-center justify-center">
            <div className="text-lg">Something went wrong.</div>
          </div>
        }
      >
        <RouterProvider router={router} />
      </Sentry.ErrorBoundary>
    </StrictMode>,
  )
}
