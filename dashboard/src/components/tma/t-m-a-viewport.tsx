import { useEffect } from 'react'
import { viewport } from '@tma.js/sdk'
import { useTMA } from '@/shared/tma'

export function TMAViewport() {
  const { isTma, platform } = useTMA()

  useEffect(() => {
    if (!isTma || !viewport.mount.isAvailable()) return
    async function configureViewport() {
      if (!viewport.isMounted()) await viewport.mount()
      if (!viewport.isCssVarsBound()) viewport.bindCssVars()
      if (
        (platform === 'android' || platform === 'ios') &&
        !viewport.isFullscreen() &&
        viewport.requestFullscreen.isAvailable()
      ) {
        await viewport.requestFullscreen()
      }
    }
    void configureViewport().catch((error: unknown) =>
      console.error('Could not configure Telegram viewport', error),
    )
  }, [isTma, platform])

  return null
}
