import { describe, expect, it } from 'vitest'
import { createSettings } from './settings'

describe('settings', () => {
  it('uses defaults when env is empty', () => {
    const settings = createSettings({})

    expect(settings.apiBaseUrl).toBe('/api')
    expect(settings.proxy.path).toBe('/api')
    expect(settings.proxy.target).toBe('http://127.0.0.1:8075')
    expect(settings.sentry.enabled).toBe(false)
    expect(settings.sentry.tracesSampleRate).toBe(0.1)
  })

  it('overrides values from env', () => {
    const settings = createSettings({
      VITE_API_URL: 'https://api.example.com',
      VITE_PROXY_PATH: '/proxy',
      VITE_PROXY_TARGET: 'https://proxy.example.com',
      VITE_SENTRY_DSN: 'https://dsn.ingest',
      VITE_SENTRY_ENVIRONMENT: 'staging',
      VITE_SENTRY_RELEASE: '1.2.3',
      VITE_SENTRY_TRACES_SAMPLE_RATE: '0.75',
      VITE_SENTRY_ENABLED: 'true',
    })

    expect(settings.apiBaseUrl).toBe('https://api.example.com')
    expect(settings.proxy.path).toBe('/proxy')
    expect(settings.proxy.target).toBe('https://proxy.example.com')
    expect(settings.sentry.dsn).toBe('https://dsn.ingest')
    expect(settings.sentry.environment).toBe('staging')
    expect(settings.sentry.release).toBe('1.2.3')
    expect(settings.sentry.tracesSampleRate).toBe(0.75)
    expect(settings.sentry.enabled).toBe(true)
  })

  it('disables sentry when explicitly turned off', () => {
    const settings = createSettings({
      VITE_SENTRY_DSN: 'https://dsn.ingest',
      VITE_SENTRY_ENABLED: 'false',
    })

    expect(settings.sentry.enabled).toBe(false)
  })
})
