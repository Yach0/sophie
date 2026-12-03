import { useEffect, useEffectEvent } from 'react'
import { settingsButton } from '@tma.js/sdk'
import { useTMA } from '@/shared/tma'

export function TMASettingsButton({ onOpen }: { onOpen: () => void }) {
  const { isTma } = useTMA()
  const openSettings = useEffectEvent(onOpen)

  useEffect(() => {
    if (!isTma || !settingsButton.mount.isAvailable()) return
    if (!settingsButton.isMounted()) settingsButton.mount()
    settingsButton.show()
    const unsubscribe = settingsButton.onClick(() => openSettings())
    return () => {
      unsubscribe()
      settingsButton.hide()
    }
  }, [isTma])

  return null
}
