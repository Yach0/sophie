import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthService } from './auth-service'
import { resetAuthTokenCache } from './auth-token'

// Mock API
const mockApi = vi.hoisted(() => ({
  POST: vi.fn(),
}))

vi.mock('./api', () => ({
  api: mockApi,
}))

// Mock storage (used only for legacy cleanup)
const mockStorage = vi.hoisted(() => ({
  get: vi.fn(),
  set: vi.fn(),
  remove: vi.fn(),
}))

const STORAGE_KEYS = vi.hoisted(
  () =>
    ({
      SELECTED_GROUP: 'selected_group',
      LEGACY_ACCESS_TOKEN: 'access_token',
      LEGACY_REFRESH_TOKEN: 'refresh_token',
    }) as const,
)

vi.mock('./storage', () => ({
  storage: mockStorage,
  STORAGE_KEYS,
}))

// Mock sessionStorage
const mockSessionStorage = (() => {
  let store: Record<string, string> = {}
  return {
    getItem: vi.fn((key: string) => store[key] ?? null),
    setItem: vi.fn((key: string, value: string) => {
      store[key] = value
    }),
    removeItem: vi.fn((key: string) => {
      delete store[key]
    }),
    clear: vi.fn(() => {
      store = {}
    }),
  }
})()

Object.defineProperty(globalThis, 'sessionStorage', {
  value: mockSessionStorage,
  writable: true,
})

describe('AuthService', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    resetAuthTokenCache()
    mockSessionStorage.clear()
    // Reset static state - access private static properties for testing
    ;(AuthService as any)['isRefreshing'] = false
    ;(AuthService as any)['refreshPromise'] = null
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  describe('refreshToken', () => {
    it('should return null when no refresh token is stored', async () => {
      const result = await AuthService.refreshToken()

      expect(result).toBeNull()
      expect(mockSessionStorage.getItem).toHaveBeenCalledWith('sh_rt')
    })

    it('should refresh token successfully', async () => {
      const mockRefreshToken = 'refresh-token-123'
      const mockNewAccessToken = 'new-access-token-456'
      const mockNewRefreshToken = 'new-refresh-token-789'

      mockSessionStorage.getItem.mockReturnValue(mockRefreshToken)
      mockApi.POST.mockResolvedValue({
        data: {
          access_token: mockNewAccessToken,
          refresh_token: mockNewRefreshToken,
        },
        error: null,
        response: { status: 200 },
      })

      const result = await AuthService.refreshToken()

      expect(result).toBe(mockNewAccessToken)
      // Access token should NOT be persisted to storage
      expect(mockStorage.set).not.toHaveBeenCalled()
      // Refresh token should be stored in sessionStorage
      expect(mockSessionStorage.setItem).toHaveBeenCalledWith(
        'sh_rt',
        mockNewRefreshToken,
      )
    })

    it('should handle 401/403 errors by clearing tokens', async () => {
      const mockRefreshToken = 'expired-refresh-token'

      mockSessionStorage.getItem.mockReturnValue(mockRefreshToken)
      mockApi.POST.mockResolvedValue({
        data: null,
        error: { detail: 'Token expired' },
        response: { status: 401 },
      })

      const result = await AuthService.refreshToken()

      expect(result).toBeNull()
      // Should clean up sessionStorage
      expect(mockSessionStorage.removeItem).toHaveBeenCalledWith('sh_rt')
      // Should clean up legacy localStorage keys
      expect(mockStorage.remove).toHaveBeenCalledWith(
        STORAGE_KEYS.LEGACY_ACCESS_TOKEN,
      )
      expect(mockStorage.remove).toHaveBeenCalledWith(
        STORAGE_KEYS.LEGACY_REFRESH_TOKEN,
      )
    })

    it('should handle API errors gracefully', async () => {
      const mockRefreshToken = 'refresh-token-123'

      mockSessionStorage.getItem.mockReturnValue(mockRefreshToken)
      mockApi.POST.mockResolvedValue({
        data: null,
        error: { detail: 'Server error' },
        response: { status: 500 },
      })

      const result = await AuthService.refreshToken()

      expect(result).toBeNull()
    })

    it('should handle network errors gracefully', async () => {
      const mockRefreshToken = 'refresh-token-123'
      const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})

      mockSessionStorage.getItem.mockReturnValue(mockRefreshToken)
      mockApi.POST.mockRejectedValue(new Error('Network error'))

      const result = await AuthService.refreshToken()

      expect(result).toBeNull()
      expect(consoleSpy).toHaveBeenCalledWith(
        'Failed to refresh token',
        expect.any(Error),
      )

      consoleSpy.mockRestore()
    })
  })

  describe('setTokens', () => {
    it('should store access token in memory and refresh token in sessionStorage', () => {
      const accessToken = 'access-token-123'
      const refreshToken = 'refresh-token-456'

      AuthService.setTokens(accessToken, refreshToken)

      // Access token should be in memory (retrievable via getAccessToken)
      expect(AuthService.getAccessToken()).toBe(accessToken)
      // Access token should NOT be persisted to localStorage
      expect(mockStorage.set).not.toHaveBeenCalled()
      // Refresh token should be stored in sessionStorage
      expect(mockSessionStorage.setItem).toHaveBeenCalledWith(
        'sh_rt',
        refreshToken,
      )
    })
  })

  describe('clearTokens', () => {
    it('should remove tokens from memory and sessionStorage, and clean up legacy storage', () => {
      // Set up tokens first
      AuthService.setTokens('access-token', 'refresh-token')

      AuthService.clearTokens()

      // Access token should be cleared from memory
      expect(AuthService.getAccessToken()).toBeNull()
      // Refresh token should be removed from sessionStorage
      expect(mockSessionStorage.removeItem).toHaveBeenCalledWith('sh_rt')
      // Legacy localStorage keys should be cleaned up
      expect(mockStorage.remove).toHaveBeenCalledWith(
        STORAGE_KEYS.LEGACY_ACCESS_TOKEN,
      )
      expect(mockStorage.remove).toHaveBeenCalledWith(
        STORAGE_KEYS.LEGACY_REFRESH_TOKEN,
      )
    })
  })

  describe('getAccessToken', () => {
    it('should return access token from memory', () => {
      const token = 'access-token-123'
      AuthService.setTokens(token, 'refresh-token')

      const result = AuthService.getAccessToken()

      expect(result).toBe(token)
      // Should NOT read from localStorage
      expect(mockStorage.get).not.toHaveBeenCalled()
    })

    it('should return null when no token is in memory', () => {
      const result = AuthService.getAccessToken()

      expect(result).toBeNull()
    })
  })

  describe('getRefreshToken', () => {
    it('should return refresh token from sessionStorage', () => {
      const token = 'refresh-token-123'
      mockSessionStorage.getItem.mockReturnValue(token)

      const result = AuthService.getRefreshToken()

      expect(result).toBe(token)
      expect(mockSessionStorage.getItem).toHaveBeenCalledWith('sh_rt')
    })

    it('should return null when no token is stored', () => {
      mockSessionStorage.getItem.mockReturnValue(null)

      const result = AuthService.getRefreshToken()

      expect(result).toBeNull()
    })
  })

  describe('isAuthenticated', () => {
    it('should return true when access token exists in memory', () => {
      AuthService.setTokens('access-token-123', 'refresh-token')

      const result = AuthService.isAuthenticated()

      expect(result).toBe(true)
    })

    it('should return false when no access token in memory', () => {
      const result = AuthService.isAuthenticated()

      expect(result).toBe(false)
    })
  })

  describe('initializeAuth', () => {
    it('should refresh token when refresh token exists in sessionStorage', async () => {
      mockSessionStorage.getItem.mockReturnValue('stored-refresh-token')

      mockApi.POST.mockResolvedValue({
        data: { access_token: 'new-token', refresh_token: 'new-refresh' },
        error: null,
        response: { status: 200 },
      })

      const result = await AuthService.initializeAuth()

      expect(result).toBe('new-token')
    })

    it('should return null if refresh fails', async () => {
      mockSessionStorage.getItem.mockReturnValue('stored-refresh-token')

      mockApi.POST.mockResolvedValue({
        data: null,
        error: { detail: 'Refresh failed' },
        response: { status: 401 },
      })

      const result = await AuthService.initializeAuth()

      expect(result).toBeNull()
    })

    it('should return null when no refresh token in sessionStorage', async () => {
      mockSessionStorage.getItem.mockReturnValue(null)

      const result = await AuthService.initializeAuth()

      expect(result).toBeNull()
      expect(mockApi.POST).not.toHaveBeenCalled()
    })
  })
})
