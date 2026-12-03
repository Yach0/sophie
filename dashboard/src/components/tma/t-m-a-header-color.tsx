import { useEffect } from 'react'
import { miniApp } from '@tma.js/sdk'
import { useTheme } from '@/shared/theme'
import { useTMA } from '@/shared/tma'

export function TMAHeaderColor() {
  const { isTma } = useTMA()
  const { resolvedTheme } = useTheme()

  useEffect(() => {
    if (!isTma) return
    if (!miniApp.isMounted() && miniApp.mount.isAvailable()) miniApp.mount()
    if (miniApp.setHeaderColor.isAvailable()) {
      miniApp.setHeaderColor(resolvedTheme === 'dark' ? '#000000' : '#ffffff')
    }
  }, [isTma, resolvedTheme])

  return null
}
