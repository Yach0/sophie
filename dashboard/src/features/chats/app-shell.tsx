import { useQuery } from '@tanstack/react-query'
import {
  Link,
  useCanGoBack,
  useRouter,
  useRouterState,
} from '@tanstack/react-router'
import { ArrowLeft, LogOut, Settings } from 'lucide-react'
import { lazy, Suspense, useState, useSyncExternalStore } from 'react'
import type { ReactNode } from 'react'
import { toast } from 'sonner'
import { t } from 'ttag'
import { SettingsDialog } from '@/components/dashboard/settings-dialog'
import { Button, buttonVariants } from '@/components/ui/button'
import { useLogoutMutation } from '@/features/auth/api'
import type { CurrentUserResponse } from '@/features/auth/api'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { useTMA } from '@/shared/tma'
import { chatsQueryOptions } from './api'
import { Avatar } from './chat-avatar'
import { chatModules } from './modules'

const LazyTMABackButton = lazy(() =>
  import('@/components/tma/t-m-a-back-button').then(({ TMABackButton }) => ({
    default: TMABackButton,
  })),
)
const LazyTMASettingsButton = lazy(() =>
  import('@/components/tma/t-m-a-settings-button').then(
    ({ TMASettingsButton }) => ({ default: TMASettingsButton }),
  ),
)

function subscribeToHydration() {
  return () => {}
}

export function AppShell({
  session,
  children,
}: {
  session: CurrentUserResponse
  children: ReactNode
}) {
  useLocale()
  const router = useRouter()
  const canGoBackInHistory = useCanGoBack()
  const hydrated = useSyncExternalStore(
    subscribeToHydration,
    () => true,
    () => false,
  )
  const canGoBack = hydrated && canGoBackInHistory
  const { isTma } = useTMA()
  const pathname = useRouterState({
    select: (state) => state.location.pathname,
  })
  const [, workspace, chatIid, section] = pathname.split('/')
  const activeChat = workspace === 'chats' ? chatIid : undefined
  const destination =
    chatModules().find((module) => module.section === section)?.to ??
    '/chats/$chatIid'
  const chats = useQuery(chatsQueryOptions())
  const [settingsOpen, setSettingsOpen] = useState(false)
  const logout = useLogoutMutation()
  const userName = [session.first_name, session.last_name]
    .filter(Boolean)
    .join(' ')

  function back() {
    if (canGoBack) router.history.back()
    else void router.navigate({ to: '/', search: { pick: true } })
  }

  return (
    <div className="min-h-svh bg-background">
      {isTma && (
        <Suspense fallback={null}>
          <LazyTMABackButton
            visible={canGoBack || pathname !== '/'}
            onBack={back}
          />
          <LazyTMASettingsButton onOpen={() => setSettingsOpen(true)} />
        </Suspense>
      )}
      <header className="sticky top-0 z-30 border-b bg-background/95">
        <nav
          aria-label={t`Workspace navigation`}
          className="mx-auto flex max-w-6xl flex-wrap items-center gap-2 px-4 py-3"
        >
          <Button
            size="icon"
            variant="ghost"
            aria-label={t`Back`}
            onClick={back}
            disabled={!canGoBack && pathname === '/'}
          >
            <ArrowLeft />
          </Button>
          <Link
            to="/"
            search={{ pick: true }}
            className="mr-2 font-semibold text-primary"
          >
            SophieHub
          </Link>
          <select
            className="h-9 max-w-48 rounded-md border bg-background px-2 text-sm"
            aria-label={t`Switch chat`}
            disabled={!chats.data?.length}
            value={
              chats.data?.some((chat) => chat.chat_iid === activeChat)
                ? activeChat
                : ''
            }
            onChange={(event) => {
              const selected = event.currentTarget.value
              if (selected)
                void router.navigate({
                  to: destination,
                  params: { chatIid: selected },
                })
            }}
          >
            <option value="" disabled>{t`Select a chat`}</option>
            {chats.data?.map((chat) => (
              <option key={chat.chat_iid} value={chat.chat_iid}>
                {chat.title}
              </option>
            ))}
          </select>
          <Link
            to="/federations"
            className={buttonVariants({ variant: 'ghost' })}
            activeProps={{ className: 'bg-muted' }}
          >{t`Federations`}</Link>
          {session.is_operator && (
            <Link
              to="/operator"
              className={buttonVariants({ variant: 'ghost' })}
              activeProps={{ className: 'bg-muted' }}
            >{t`Operator`}</Link>
          )}
          <div className="ml-auto flex items-center gap-2">
            <span
              className="flex items-center gap-2 text-sm font-medium"
              title={userName}
            >
              <Avatar name={userName} />
              <span className="hidden max-w-36 truncate md:inline">
                {userName}
              </span>
            </span>
            <Button
              size="icon"
              variant="ghost"
              aria-label={t`Settings`}
              onClick={() => setSettingsOpen(true)}
            >
              <Settings />
            </Button>
            <Button
              size="icon"
              variant="ghost"
              aria-label={t`Sign out`}
              disabled={logout.isPending}
              onClick={() =>
                logout.mutate(undefined, {
                  onError: (error) => toast.error(getApiErrorMessage(error)),
                })
              }
            >
              <LogOut />
            </Button>
          </div>
        </nav>
      </header>
      <main className="mx-auto w-full max-w-6xl px-4 py-6">{children}</main>
      <SettingsDialog open={settingsOpen} onOpenChange={setSettingsOpen} />
    </div>
  )
}
