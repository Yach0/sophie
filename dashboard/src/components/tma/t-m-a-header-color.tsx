'use client'

import { useEffect } from 'react'
import { miniApp } from '@tma.js/sdk'
import { isTMA } from '@tma.js/sdk-react'
import { useTheme } from '@/lib/theme-provider'

function updateTelegramHeaderColor(
  theme: ReturnType<typeof useTheme>['theme'],
) {
  if (!miniApp.isMounted()) {
    miniApp.mount()
  }

  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
  const isDark = theme === 'dark' || (theme === 'system' && prefersDark)
  const color = isDark ? '#000000' : '#ffffff'

  if (miniApp.setHeaderColor.isAvailable()) {
    miniApp.setHeaderColor(color)
  }
}

export function TMAHeaderColor() {
  const { theme } = useTheme()

  useEffect(() => {
    if (!isTMA()) return

    try {
      updateTelegramHeaderColor(theme)
    } catch (err) {
      console.error('Failed to set Telegram Header Color:', err)
    }
  }, [theme])

  if (!isTMA()) return null

  return null
}
