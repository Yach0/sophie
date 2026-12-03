import { createFileRoute, useNavigate, useSearch } from '@tanstack/react-router'
import { useEffect, useRef } from 'react'
import { useAuth } from '@/lib/auth-context'
import { Loading } from '@/components/ui/loading'

type TelegramSearch = {
  id: string
  first_name: string
  last_name?: string
  username?: string
  photo_url?: string
  auth_date: string
  hash: string
}

function sanitizeString(value: unknown, maxLength = 256): string {
  if (typeof value !== 'string') return ''
  // Remove any HTML/script content and limit length
  return value.replace(/<[^>]*>/g, '').slice(0, maxLength)
}

function isValidNumericString(value: unknown): boolean {
  return typeof value === 'string' && /^\d+$/.test(value)
}

function isValidHash(value: unknown): boolean {
  return typeof value === 'string' && /^[a-f0-9]{64}$/i.test(value)
}

export const Route = createFileRoute('/widget-login')({
  validateSearch: (search: Record<string, unknown>): TelegramSearch => {
    const id = sanitizeString(search.id, 20)
    const authDate = sanitizeString(search.auth_date, 20)
    const hash = sanitizeString(search.hash, 64)

    return {
      id: isValidNumericString(id) ? id : '',
      first_name: sanitizeString(search.first_name, 64),
      last_name: search.last_name
        ? sanitizeString(search.last_name, 64)
        : undefined,
      username: search.username
        ? sanitizeString(search.username, 32)
        : undefined,
      photo_url: search.photo_url
        ? sanitizeString(search.photo_url, 512)
        : undefined,
      auth_date: isValidNumericString(authDate) ? authDate : '',
      hash: isValidHash(hash) ? hash : '',
    }
  },
  component: WidgetLoginPage,
})

function WidgetLoginPage() {
  const search = useSearch({ from: '/widget-login' })
  const { loginWidget, isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const loginAttempted = useRef(false)

  useEffect(() => {
    if (isAuthenticated) {
      navigate({ to: '/' })
      return
    }

    const doLogin = async () => {
      if (search.hash && search.id && !loginAttempted.current) {
        loginAttempted.current = true
        try {
          await loginWidget({
            ...search,
            id: Number(search.id),
            auth_date: Number(search.auth_date),
          })
          // The isAuthenticated effect or handleAuthResponse should eventually trigger navigation
          // but we can also do it here explicitly
          navigate({ to: '/' })
        } catch (error) {
          console.error('Widget login failed:', error)
          navigate({ to: '/login' })
        }
      } else if (!search.hash && !loginAttempted.current) {
        navigate({ to: '/login' })
      }
    }

    doLogin()
  }, [search, loginWidget, navigate, isAuthenticated])

  return (
    <div className="flex min-h-screen items-center justify-center">
      <Loading text="Authenticating with Telegram..." />
    </div>
  )
}
