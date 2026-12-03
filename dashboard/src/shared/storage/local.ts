export function localPreference(key: string) {
  return {
    get(): string | null {
      try {
        return typeof window === 'undefined'
          ? null
          : window.localStorage.getItem(key)
      } catch {
        return null
      }
    },
    set(value: string): void {
      try {
        if (typeof window !== 'undefined')
          window.localStorage.setItem(key, value)
      } catch {
        // Preferences still work in memory when storage is disabled.
      }
    },
  }
}
