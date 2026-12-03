import { useEffect } from 'react'
import { backButton } from '@tma.js/sdk'
import { isTMA } from '@tma.js/sdk-react'
import { useRouter, useRouterState } from '@tanstack/react-router'

export function TMABackButton() {
  const router = useRouter()
  const canGoBack = useRouterState({
    select: (state) => state.location.pathname !== '/',
  })

  useEffect(() => {
    if (!isTMA()) return

    const initBackButton = () => {
      try {
        if (!backButton.isMounted()) {
          backButton.mount()
        }

        const handleClick = () => {
          router.history.back()
        }

        const offClick = backButton.onClick(handleClick)

        if (canGoBack) {
          backButton.show()
        } else {
          backButton.hide()
        }

        return () => {
          offClick()
        }
      } catch (err) {
        console.error('Failed to initialize Telegram BackButton:', err)
      }
    }

    const cleanup = initBackButton()

    return () => {
      cleanup?.()
    }
  }, [router, canGoBack])

  if (!isTMA()) return null

  return null
}
