/**
 * Safe detection of Telegram Mini App environment.
 * Extracted as a standalone module to avoid importing @tma.js/sdk-react at the
 * route module level, which can break SSR module evaluation in TanStack Start.
 */
export const isTelegramMiniApp = (() => {
  if (typeof window === 'undefined') {
    return false
  }

  try {
    return Boolean((window as unknown as Record<string, unknown>).Telegram)
  } catch {
    return false
  }
})()
