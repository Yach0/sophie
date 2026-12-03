import { useCallback, useEffect, useReducer } from 'react'
import { setAuthToken } from './api'
import { authApi } from './auth-api'
import { AUTH_TOKEN_CHANGED_EVENT, getAuthToken } from './auth-token'
import { AuthService } from './auth-service'
import { getStrictContext } from './get-strict-context'
import type { WidgetLoginData } from './widget-login'
import type { ReactNode } from 'react'

interface AuthContextType {
  isAuthenticated: boolean
  token: string | null
  isLoading: boolean
  loginOperator: (operatorToken: string) => Promise<void>
  loginTMA: (initData: string) => Promise<void>
  loginWidget: (data: WidgetLoginData) => Promise<void>
  logout: () => void
}

interface AuthState {
  token: string | null
  isLoading: boolean
}

type AuthAction =
  | { type: 'set-loading'; isLoading: boolean }
  | { type: 'set-token'; token: string | null }

const UNPROTECTED_ROUTES = ['/login', '/login-op']
const AUTH_INITIALIZATION_TIMEOUT_MS = 5000

const [AuthContextProvider, useAuth] =
  getStrictContext<AuthContextType>('AuthProvider')

function authReducer(state: AuthState, action: AuthAction): AuthState {
  if (action.type === 'set-loading') {
    return { ...state, isLoading: action.isLoading }
  }

  return {
    ...state,
    token: action.token,
  }
}

async function requestOperatorLogin(
  operatorToken: string,
  handleAuthResponse: (data: {
    access_token: string
    refresh_token: string
  }) => void,
) {
  const { data, error } = await authApi.login(operatorToken)
  if (error) {
    throw new Error('Login failed')
  }

  handleAuthResponse(data)
}

async function requestTmaLogin(
  initData: string,
  handleAuthResponse: (data: {
    access_token: string
    refresh_token: string
  }) => void,
) {
  const { data, error } = await authApi.loginTMA(initData)
  if (error) {
    throw new Error('TMA login failed')
  }

  handleAuthResponse(data)
}

async function requestWidgetLogin(
  widgetData: WidgetLoginData,
  handleAuthResponse: (data: {
    access_token: string
    refresh_token: string
  }) => void,
) {
  const { data, error } = await authApi.loginWidget(widgetData)
  if (error) {
    throw new Error('Widget login failed')
  }

  handleAuthResponse(data)
}

function runAuthAction(
  action: () => Promise<void>,
  setLoading: (isLoading: boolean) => void,
  logError: (error: unknown) => void,
) {
  setLoading(true)

  return action().then(
    () => {
      setLoading(false)
    },
    (error) => {
      logError(error)
      setLoading(false)
      throw error
    },
  )
}

function getTelegramInitData() {
  if (typeof window === 'undefined') {
    return null
  }

  const telegram = (
    window as typeof window & {
      Telegram?: { WebApp?: { initData?: string } }
    }
  ).Telegram

  return telegram?.WebApp?.initData || null
}

export function getAuthRedirectPath({
  isAuthenticated,
  isLoading,
  pathname,
  telegramMiniApp,
}: {
  isAuthenticated: boolean
  isLoading: boolean
  pathname: string
  telegramMiniApp: boolean
}) {
  const isPublicPath = UNPROTECTED_ROUTES.includes(pathname)

  if (isLoading && !isPublicPath) {
    return 'loading'
  }

  if (!isAuthenticated && !isPublicPath) {
    return telegramMiniApp && isLoading ? 'loading' : '/login'
  }

  return null
}

async function initializeSession(
  handleAuthResponse: (data: {
    access_token: string
    refresh_token: string
  }) => void,
) {
  const restoredToken = await AuthService.initializeAuth()
  if (restoredToken) {
    setAuthToken(restoredToken)
    return restoredToken
  }

  const initDataRaw = getTelegramInitData()
  if (!initDataRaw) {
    return null
  }

  const { data, error } = await authApi.loginTMA(initDataRaw)
  if (error) {
    throw new Error('TMA login failed')
  }

  handleAuthResponse(data)
  return data.access_token
}

function withTimeout<T>(promise: Promise<T>, timeoutMs: number): Promise<T> {
  return new Promise((resolve, reject) => {
    const timeoutId = window.setTimeout(() => {
      reject(new Error('Authentication initialization timed out'))
    }, timeoutMs)

    promise.then(
      (value) => {
        window.clearTimeout(timeoutId)
        resolve(value)
      },
      (error: unknown) => {
        window.clearTimeout(timeoutId)
        reject(error)
      },
    )
  })
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(authReducer, {
    token: null,
    isLoading: true,
  })

  const setLoading = useCallback((isLoading: boolean) => {
    dispatch({ type: 'set-loading', isLoading })
  }, [])

  const applyToken = useCallback((token: string | null) => {
    dispatch({ type: 'set-token', token })
  }, [])

  const handleAuthResponse = useCallback(
    (data: { access_token: string; refresh_token: string }) => {
      applyToken(
        AuthService.applySession(data.access_token, data.refresh_token),
      )
    },
    [applyToken],
  )

  const loginOperator = useCallback(
    (operatorToken: string) =>
      runAuthAction(
        () => requestOperatorLogin(operatorToken, handleAuthResponse),
        setLoading,
        (error) => {
          console.error(error)
        },
      ),
    [handleAuthResponse, setLoading],
  )

  const loginTMA = useCallback(
    (initData: string) =>
      runAuthAction(
        () => requestTmaLogin(initData, handleAuthResponse),
        setLoading,
        (error) => {
          console.error('TMA login exception:', error)
        },
      ),
    [handleAuthResponse, setLoading],
  )

  const loginWidget = useCallback(
    (widgetData: WidgetLoginData) =>
      runAuthAction(
        () => requestWidgetLogin(widgetData, handleAuthResponse),
        setLoading,
        (error) => {
          console.error('Widget login exception:', error)
        },
      ),
    [handleAuthResponse, setLoading],
  )

  const logout = useCallback(() => {
    // Clear all stored auth state comprehensively
    applyToken(AuthService.clearSession())
    // Note: Server-side token revocation requires a POST /auth/logout endpoint
    // which should be implemented on the backend for complete security.
  }, [applyToken])

  useEffect(() => {
    let isCancelled = false

    void withTimeout(
      initializeSession(handleAuthResponse),
      AUTH_INITIALIZATION_TIMEOUT_MS,
    )
      .then((authResult) => {
        if (isCancelled) {
          return
        }

        applyToken(authResult)
      })
      .catch((error) => {
        if (!isCancelled) {
          console.error('Authentication initialization failed:', error)
          applyToken(AuthService.clearSession())
        }
      })
      .finally(() => {
        if (!isCancelled) {
          setLoading(false)
        }
      })

    return () => {
      isCancelled = true
    }
  }, [applyToken, handleAuthResponse, setLoading])

  useEffect(() => {
    const syncAuthToken = () => {
      applyToken(getAuthToken())
    }

    window.addEventListener(AUTH_TOKEN_CHANGED_EVENT, syncAuthToken)
    return () => {
      window.removeEventListener(AUTH_TOKEN_CHANGED_EVENT, syncAuthToken)
    }
  }, [applyToken])

  const isAuthenticated = !!state.token

  return (
    <AuthContextProvider
      value={{
        isAuthenticated,
        token: state.token,
        isLoading: state.isLoading,
        loginOperator,
        loginTMA,
        loginWidget,
        logout,
      }}
    >
      {children}
    </AuthContextProvider>
  )
}

export { useAuth }
