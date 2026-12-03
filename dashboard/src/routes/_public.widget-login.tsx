import {
  Link,
  createFileRoute,
  useLocation,
  useRouter,
} from '@tanstack/react-router'
import { useEffect, useEffectEvent, useRef } from 'react'
import { t } from 'ttag'
import { useWidgetLoginMutation } from '@/features/auth/api'
import { readWidgetLogin } from '@/features/auth/widget'
import { isApiErrorStatus } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_public/widget-login')({
  component: WidgetLoginPage,
})

function WidgetLoginPage() {
  useLocale()
  const { redirect } = Route.useSearch()
  const search = useLocation({ select: (location) => location.searchStr })
  const router = useRouter()
  const login = useWidgetLoginMutation()
  const attempted = useRef<string | undefined>(undefined)
  const widget = readWidgetLogin(
    Object.fromEntries(new URLSearchParams(search)),
  )
  const exchange = useEffectEvent(() => {
    if (!widget) return
    login.mutate(widget, {
      onSuccess: (session) => {
        if (session)
          void router.navigate({ href: redirect ?? '/', replace: true })
      },
    })
  })

  useEffect(() => {
    if (attempted.current === search) return
    attempted.current = search
    exchange()
  }, [search])

  if (widget && !login.isError && (!login.isSuccess || login.data))
    return <p role="status">{t`Signing in with Telegram…`}</p>

  return (
    <>
      <h1 className="text-xl font-semibold">{t`Telegram sign-in failed`}</h1>
      {isApiErrorStatus(login.error, 403) && (
        <p role="alert" className="text-sm text-destructive">
          {t`Telegram sign-in was rejected. Start a new sign-in from the login page.`}
        </p>
      )}
      <Link
        to="/login"
        replace
        search={{ redirect }}
        className="w-fit text-sm text-primary underline"
      >{t`Try signing in again`}</Link>
    </>
  )
}
