const obsoleteCredentials = [
  ['localStorage', ['access_token', 'refresh_token']],
  ['sessionStorage', ['sh_rt']],
] as const

export function removeObsoleteCredentials(): void {
  for (const [storageName, keys] of obsoleteCredentials) {
    try {
      const storage = window[storageName]
      for (const key of keys) storage.removeItem(key)
    } catch {
      // Some browser settings block access to Web Storage.
    }
  }
}
