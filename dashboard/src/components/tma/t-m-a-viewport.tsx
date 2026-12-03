'use client'

import { useEffect } from 'react'
import { viewport } from '@tma.js/sdk'
import { isTMA, useLaunchParams } from '@tma.js/sdk-react'

async function initTelegramViewport(platform: string) {
  if (!viewport.isMounted()) {
    await viewport.mount()
  }

  if (!viewport.isCssVarsBound()) {
    viewport.bindCssVars()
  }

  const isMobile = platform === 'android' || platform === 'ios'

  if (isMobile && !viewport.isFullscreen()) {
    await viewport.requestFullscreen()
  }
}

export function TMAViewport() {
  const lp = useLaunchParams()

  useEffect(() => {
    if (!isTMA()) return

    initTelegramViewport(lp.tgWebAppPlatform).catch((err: unknown) => {
      console.error('Failed to initialize Telegram Viewport:', err)
    })
  }, [lp.tgWebAppPlatform])

  if (!isTMA()) return null

  return null
}
