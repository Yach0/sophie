/**
 * Authentication Service
 * Handles token refresh logic and authentication utilities
 */

import { api } from './api'
import {
  clearTokens,
  getAuthToken,
  getRefreshToken,
  setTokens,
} from './auth-token'

export class AuthService {
  private static isRefreshing = false
  private static refreshPromise: Promise<string | null> | null = null
  /**
   * Refresh the authentication token
   * @returns Promise<string | null> - New access token or null if refresh failed
   */
  static async refreshToken(): Promise<string | null> {
    const storedRefreshToken = getRefreshToken()
    if (!storedRefreshToken) return null

    // Prevent multiple simultaneous refresh attempts
    if (this.isRefreshing && this.refreshPromise) {
      return this.refreshPromise
    }

    this.isRefreshing = true
    this.refreshPromise = this.performTokenRefresh(storedRefreshToken)

    try {
      const result = await this.refreshPromise
      return result
    } finally {
      this.isRefreshing = false
      this.refreshPromise = null
    }
  }

  /**
   * Perform the actual token refresh API call
   * @private
   */
  private static async performTokenRefresh(
    refreshToken: string,
  ): Promise<string | null> {
    try {
      const { data, error, response } = await api.POST('/auth/refresh', {
        body: { refresh_token: refreshToken },
      })

      if (error) {
        if (response.status === 401 || response.status === 403) {
          this.clearTokens()
        }
        return null
      }

      this.setTokens(data.access_token, data.refresh_token)
      return data.access_token
    } catch (error) {
      console.error('Failed to refresh token', error)
      return null
    }
  }

  /**
   * Set both access and refresh tokens
   */
  static setTokens(accessToken: string, refreshToken: string): void {
    setTokens(accessToken, refreshToken)
  }

  /**
   * Clear all authentication tokens
   */
  static clearTokens(): void {
    clearTokens()
  }

  /**
   * Get the current access token
   */
  static getAccessToken(): string | null {
    return getAuthToken()
  }

  /**
   * Get the current refresh token
   */
  static getRefreshToken(): string | null {
    return getRefreshToken()
  }

  static applySession(accessToken: string, refreshToken: string): string {
    this.setTokens(accessToken, refreshToken)
    return this.getAccessToken() || accessToken
  }

  static clearSession(): null {
    this.clearTokens()
    return null
  }

  /**
   * Check if user is authenticated (has valid access token)
   */
  static isAuthenticated(): boolean {
    return !!this.getAccessToken()
  }

  /**
   * Initialize authentication on app startup
   * On page load, the access token is not available (memory-only).
   * We rely on the refresh token from sessionStorage to obtain a new access token.
   */
  static async initializeAuth(): Promise<string | null> {
    // Access token lives in memory only, so on fresh page load it's always null.
    // Check if we have a refresh token in sessionStorage and use it to get a new access token.
    const refreshToken = this.getRefreshToken()
    if (refreshToken) {
      const newToken = await this.refreshToken()
      return newToken
    }
    return null
  }
}
