import { useEffect, useEffectEvent, useRef } from 'react'

interface TelegramUser {
  id: number
  first_name: string
  last_name?: string
  username?: string
  photo_url?: string
  auth_date: number
  hash: string
}

interface TelegramLoginWidgetProps {
  botName: string
  onAuth?: (user: TelegramUser) => void
  authUrl?: string
  size?: 'large' | 'medium' | 'small'
  requestAccess?: string
  usePic?: boolean
}

export function TelegramLoginWidget({
  botName,
  onAuth,
  authUrl,
  size = 'large',
  requestAccess = 'write',
  usePic = true,
}: TelegramLoginWidgetProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const handleAuth = useEffectEvent((user: TelegramUser) => {
    onAuth?.(user)
  })
  const hasOnAuth = Boolean(onAuth)

  useEffect(() => {
    const callbackName = `__tg_auth_${Math.random().toString(36).slice(2)}_${Date.now()}`
    const container = containerRef.current

    if (hasOnAuth) {
      ;(window as any)[callbackName] = (user: TelegramUser) => {
        handleAuth(user)
        // Immediately remove the callback after use
        delete (window as any)[callbackName]
      }
    }

    const script = document.createElement('script')
    script.src = 'https://telegram.org/js/telegram-widget.js?22'
    script.async = true
    script.setAttribute('data-telegram-login', botName)
    script.setAttribute('data-size', size)

    if (authUrl) {
      const fullUrl =
        authUrl.startsWith('http') || typeof window === 'undefined'
          ? authUrl
          : `${window.location.origin}${authUrl}`
      script.setAttribute('data-auth-url', fullUrl)
    } else if (hasOnAuth) {
      script.setAttribute('data-onauth', `${callbackName}(user)`)
    }

    script.setAttribute('data-request-access', requestAccess)
    if (!usePic) {
      script.setAttribute('data-userpic', 'false')
    }

    if (container) {
      container.appendChild(script)
    }

    return () => {
      if (container) {
        container.innerHTML = ''
      }
      if (hasOnAuth) {
        delete (window as any)[callbackName]
      }
    }
  }, [authUrl, botName, hasOnAuth, requestAccess, size, usePic])

  return <div ref={containerRef} />
}
