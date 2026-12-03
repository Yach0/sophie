import { useEffect, useEffectEvent, useRef } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Link, createFileRoute, useRouter } from '@tanstack/react-router'
import { openLinkFp } from '@tma.js/sdk'
import { t } from 'ttag'
import { TelegramLoginWidget } from '@/components/auth/telegram-login-widget'
import { Button } from '@/components/ui/button'
import {
  configQueryOptions,
  requestWidgetNonce,
  useTmaLoginMutation,
} from '@/features/auth/api'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { useTMA } from '@/shared/tma'

export const Route = createFileRoute('/_public/login')({
  loader: ({ context }) =>
    context.queryClient.ensureQueryData(configQueryOptions()),
  component: LoginPage,
})

function LoginPage() {
  useLocale()
  const router = useRouter()
  const { redirect, embed_cookie_blocked: embedCookieBlocked } =
    Route.useSearch()
  const { telegram_bot_username: botName } = Route.useLoaderData()
  const { initData, isTma } = useTMA()
  const tmaLogin = useTmaLoginMutation()
  const nonce = useMutation({ mutationFn: requestWidgetNonce })
  const requestedNonce = useRef(false)
  const attempted = useRef<string | undefined>(undefined)
  const prepareWidget = useEffectEvent(() => nonce.mutate())
  const loginFromTelegram = useEffectEvent((data: string) => {
    tmaLogin.mutate(data, {
      onSuccess: (session) => {
        if (session)
          void router.navigate({ href: redirect ?? '/', replace: true })
        else if (session === null)
          void router.navigate({
            to: '/login',
            search: { redirect, embed_cookie_blocked: 1 },
            replace: true,
          })
      },
    })
  })

  useEffect(() => {
    if (embedCookieBlocked) return
    if (!requestedNonce.current) {
      requestedNonce.current = true
      prepareWidget()
    }
    if (initData && attempted.current !== initData) {
      attempted.current = initData
      loginFromTelegram(initData)
    }
  }, [embedCookieBlocked, initData])

  const callback = redirect
    ? '/widget-login?' + new URLSearchParams({ redirect })
    : '/widget-login'

  return (
    <>
      <h1 className="text-2xl font-semibold">{t`Sign in`}</h1>
      {embedCookieBlocked ? (
        <>
          <p role="alert" className="text-sm text-destructive">
            {t`Telegram’s embedded browser blocked sign-in cookies. Open SophieHub in your browser to sign in.`}
          </p>
          <Link
            to="/login"
            search={{ redirect }}
            target="_blank"
            rel="noopener noreferrer"
            onClick={(event) => {
              if (
                isTma &&
                openLinkFp(event.currentTarget.href)._tag === 'Right'
              )
                event.preventDefault()
            }}
            className="w-fit text-sm text-primary underline"
          >{t`Open in browser`}</Link>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">{t`Sign in with Telegram to manage your chats.`}</p>
      )}
      {!embedCookieBlocked &&
        (tmaLogin.isPending ? (
          <p role="status">{t`Signing in with Telegram…`}</p>
        ) : nonce.isSuccess ? (
          <TelegramLoginWidget botName={botName} authUrl={callback} />
        ) : nonce.isError ? (
          <>
            <p role="alert" className="text-sm text-destructive">
              {t`Could not prepare Telegram sign-in.`}
            </p>
            <Button
              type="button"
              onClick={() => nonce.mutate()}
            >{t`Retry`}</Button>
          </>
        ) : (
          <p role="status">{t`Preparing Telegram sign-in…`}</p>
        ))}
      {!embedCookieBlocked && tmaLogin.error && (
        <p role="alert" className="text-destructive">
          {getApiErrorMessage(tmaLogin.error)}
        </p>
      )}
      <Link
        to="/login-op"
        search={{ redirect }}
        className="w-fit text-sm text-primary underline"
      >{t`Operator sign-in`}</Link>
    </>
  )
}
