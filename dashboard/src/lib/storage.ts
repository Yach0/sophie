/**
 * LocalStorage abstraction utility
 * Provides a safe and consistent interface for localStorage operations
 */

export const storage = {
  /**
   * Get an item from localStorage
   * @param key - The storage key
   * @returns The stored value or null if not found
   */
  get: (key: string): string | null => {
    if (typeof localStorage === 'undefined') {
      return null
    }

    try {
      return localStorage.getItem(key)
    } catch (error) {
      console.error(`Failed to get item from localStorage: ${key}`, error)
      return null
    }
  },

  /**
   * Set an item in localStorage
   * @param key - The storage key
   * @param value - The value to store
   */
  set: (key: string, value: string): void => {
    if (typeof localStorage === 'undefined') {
      return
    }

    try {
      localStorage.setItem(key, value)
    } catch (error) {
      console.error(`Failed to set item in localStorage: ${key}`, error)
    }
  },

  /**
   * Remove an item from localStorage
   * @param key - The storage key
   */
  remove: (key: string): void => {
    if (typeof localStorage === 'undefined') {
      return
    }

    try {
      localStorage.removeItem(key)
    } catch (error) {
      console.error(`Failed to remove item from localStorage: ${key}`, error)
    }
  },

  /**
   * Clear all items from localStorage
   */
  clear: (): void => {
    if (typeof localStorage === 'undefined') {
      return
    }

    try {
      localStorage.clear()
    } catch (error) {
      console.error('Failed to clear localStorage', error)
    }
  },

  /**
   * Get a JSON-parsed object from localStorage
   * @param key - The storage key
   * @returns The parsed object or null if not found/invalid
   */
  getObject: <T = unknown>(key: string): T | null => {
    try {
      const item = storage.get(key)
      return item ? JSON.parse(item) : null
    } catch (error) {
      console.error(`Failed to parse JSON from localStorage: ${key}`, error)
      return null
    }
  },

  /**
   * Store an object as JSON in localStorage
   * @param key - The storage key
   * @param value - The object to store
   */
  setObject: (key: string, value: unknown): void => {
    try {
      storage.set(key, JSON.stringify(value))
    } catch (error) {
      console.error(
        `Failed to stringify object for localStorage: ${key}`,
        error,
      )
    }
  },
}

// Storage keys constants
export const STORAGE_KEYS = {
  SELECTED_GROUP: 'selected_group',
  // Legacy keys kept for cleanup on logout
  LEGACY_ACCESS_TOKEN: 'access_token',
  LEGACY_REFRESH_TOKEN: 'refresh_token',
} as const
