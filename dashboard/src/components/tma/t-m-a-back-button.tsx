import { useEffect, useEffectEvent } from 'react'
import { backButton } from '@tma.js/sdk'
import { useTMA } from '@/shared/tma'

export function TMABackButton({
  visible,
  onBack,
}: {
  visible: boolean
  onBack: () => void
}) {
  const { isTma } = useTMA()
  const goBack = useEffectEvent(onBack)

  useEffect(() => {
    if (!isTma || !backButton.mount.isAvailable()) return
    if (!backButton.isMounted()) backButton.mount()
    if (visible) backButton.show()
    else backButton.hide()
    const unsubscribe = backButton.onClick(() => goBack())
    return () => {
      unsubscribe()
      backButton.hide()
    }
  }, [isTma, visible])
  return null
}
