import { STORAGE_KEYS, storage } from './storage'

// Access token is stored in memory only — never persisted to storage
let authToken: string | null = null

export const AUTH_TOKEN_CHANGED_EVENT = 'sophiehub:auth-token-changed'

const SESSION_REFRESH_KEY = 'sh_rt'

function notifyAuthTokenChanged() {
  if (typeof window === 'undefined') {
    return
  }

  window.dispatchEvent(new window.CustomEvent(AUTH_TOKEN_CHANGED_EVENT))
}

export const setAuthToken = (token: string | null) => {
  authToken = token
  notifyAuthTokenChanged()
  // No longer persist access token to localStorage
}

export const getAuthToken = () => {
  return authToken
}

export const getRefreshToken = (): string | null => {
  try {
    return sessionStorage.getItem(SESSION_REFRESH_KEY)
  } catch {
    return null
  }
}

export const setTokens = (accessToken: string, refreshToken: string) => {
  setAuthToken(accessToken)
  try {
    sessionStorage.setItem(SESSION_REFRESH_KEY, refreshToken)
  } catch {
    // sessionStorage unavailable (e.g. private browsing in some browsers)
  }
}

export const clearTokens = () => {
  authToken = null
  try {
    sessionStorage.removeItem(SESSION_REFRESH_KEY)
  } catch {
    // ignore
  }
  // Clean up legacy localStorage tokens from previous versions
  storage.remove(STORAGE_KEYS.LEGACY_ACCESS_TOKEN)
  storage.remove(STORAGE_KEYS.LEGACY_REFRESH_TOKEN)
  notifyAuthTokenChanged()
}

export const resetAuthTokenCache = () => {
  authToken = null
}
