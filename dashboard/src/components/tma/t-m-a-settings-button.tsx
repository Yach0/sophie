'use client'

import { useEffect, useState } from 'react'
import { settingsButton } from '@tma.js/sdk'
import { isTMA } from '@tma.js/sdk-react'
import { SettingsDialog } from '@/components/dashboard/settings-dialog'

export function TMASettingsButton() {
  const [isOpen, setIsOpen] = useState(false)

  useEffect(() => {
    if (!isTMA()) return

    try {
      if (!settingsButton.isMounted()) {
        settingsButton.mount()
      }

      settingsButton.show()

      const offClick = settingsButton.onClick(() => {
        setIsOpen(true)
      })

      return () => {
        offClick()
      }
    } catch (err) {
      console.error('Failed to initialize Telegram SettingsButton:', err)
    }
  }, [])

  if (!isTMA()) return null

  return <SettingsDialog open={isOpen} onOpenChange={setIsOpen} />
}
