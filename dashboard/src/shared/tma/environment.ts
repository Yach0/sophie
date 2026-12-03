export interface TMAEnvironment {
  isTma: boolean
  initData?: string
  platform?: string
}

export const outsideTelegram: TMAEnvironment = { isTma: false }

let detection: Promise<TMAEnvironment> | undefined

async function detectTelegram(): Promise<TMAEnvironment> {
  try {
    const [{ init, retrieveLaunchParams, retrieveRawInitData }, { isTMA }] =
      await Promise.all([import('@tma.js/sdk'), import('@tma.js/sdk-react')])
    const bridge = (
      window as Window & { Telegram?: { WebApp?: { initData?: string } } }
    ).Telegram?.WebApp
    const hasLaunchParams = isTMA()
    const initData =
      bridge?.initData || (hasLaunchParams ? retrieveRawInitData() : undefined)
    if (!initData && !hasLaunchParams) return outsideTelegram
    if (hasLaunchParams) init()
    return {
      isTma: true,
      initData,
      platform: hasLaunchParams
        ? retrieveLaunchParams().tgWebAppPlatform
        : undefined,
    }
  } catch {
    return outsideTelegram
  }
}

export function getTMAEnvironment(): Promise<TMAEnvironment> {
  if (typeof window === 'undefined') return Promise.resolve(outsideTelegram)
  return (detection ??= detectTelegram())
}
