import { describe, expect, it } from 'vitest'
import { getAuthRedirectPath } from './auth-context'

describe('getAuthRedirectPath', () => {
  it('returns loading for protected routes during auth bootstrap', () => {
    expect(
      getAuthRedirectPath({
        isAuthenticated: false,
        isLoading: true,
        pathname: '/notes',
        telegramMiniApp: false,
      }),
    ).toBe('loading')
  })

  it('allows public routes while loading', () => {
    expect(
      getAuthRedirectPath({
        isAuthenticated: false,
        isLoading: true,
        pathname: '/login',
        telegramMiniApp: false,
      }),
    ).toBeNull()
  })

  it('redirects unauthenticated web users to login', () => {
    expect(
      getAuthRedirectPath({
        isAuthenticated: false,
        isLoading: false,
        pathname: '/notes',
        telegramMiniApp: false,
      }),
    ).toBe('/login')
  })

  it('redirects unauthenticated TMA users after bootstrap fails', () => {
    expect(
      getAuthRedirectPath({
        isAuthenticated: false,
        isLoading: false,
        pathname: '/notes',
        telegramMiniApp: true,
      }),
    ).toBe('/login')
  })
})
