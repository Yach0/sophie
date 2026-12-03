type EnvValues = Record<string, string | undefined>

export interface AppSettings {
  apiBaseUrl: string
  telegramBotName: string
  proxy: {
    path: string
    target: string
  }
  sentry: {
    dsn?: string
    environment?: string
    release?: string
    tracesSampleRate: number
    enabled: boolean
  }
}

const DEFAULTS = {
  apiBaseUrl: '/api',
  telegramBotName: 'azovOttyBot',
  proxyPath: '/api',
  proxyTarget: 'http://127.0.0.1:8075',
  sentryTracesSampleRate: 0.1,
}

const resolveString = (
  value: string | undefined,
  fallback?: string,
): string | undefined => {
  const trimmed = value?.trim()
  if (trimmed) {
    return trimmed
  }
  return fallback
}

const resolveNumber = (value: string | undefined, fallback: number): number => {
  const parsed = value ? Number(value) : Number.NaN
  return Number.isFinite(parsed) ? parsed : fallback
}

const resolveBoolean = (
  value: string | undefined,
  fallback: boolean,
): boolean => {
  if (!value) {
    return fallback
  }
  const normalized = value.trim().toLowerCase()
  if (['1', 'true', 'yes', 'on'].includes(normalized)) {
    return true
  }
  if (['0', 'false', 'no', 'off'].includes(normalized)) {
    return false
  }
  return fallback
}

export const createSettings = (
  env: EnvValues = import.meta.env,
): AppSettings => {
  const dsn = resolveString(env.VITE_SENTRY_DSN)
  const enabled = resolveBoolean(env.VITE_SENTRY_ENABLED, Boolean(dsn))

  return {
    apiBaseUrl: resolveString(env.VITE_API_URL, DEFAULTS.apiBaseUrl)!,
    telegramBotName: resolveString(
      env.VITE_TELEGRAM_BOT_NAME,
      DEFAULTS.telegramBotName,
    )!,
    proxy: {
      path: resolveString(env.VITE_PROXY_PATH, DEFAULTS.proxyPath)!,
      target: resolveString(env.VITE_PROXY_TARGET, DEFAULTS.proxyTarget)!,
    },
    sentry: {
      dsn,
      environment: resolveString(env.VITE_SENTRY_ENVIRONMENT),
      release: resolveString(env.VITE_SENTRY_RELEASE),
      tracesSampleRate: resolveNumber(
        env.VITE_SENTRY_TRACES_SAMPLE_RATE,
        DEFAULTS.sentryTracesSampleRate,
      ),
      enabled,
    },
  }
}

export const settings = createSettings()
