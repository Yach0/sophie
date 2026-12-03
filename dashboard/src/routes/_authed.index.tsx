import { useQuery } from '@tanstack/react-query'
import { Link, createFileRoute, useRouter } from '@tanstack/react-router'
import { useEffect } from 'react'
import { t } from 'ttag'
import { buttonVariants } from '@/components/ui/button'
import { chatsQueryOptions } from '@/features/chats/api'
import { ChatAvatar } from '@/features/chats/chat-avatar'
import { lastChatStorage } from '@/features/chats/last-chat'
import { SyncChatsButton } from '@/features/chats/sync-button'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_authed/')({
  validateSearch: (search) =>
    search.pick === true ? { pick: true as const } : {},
  loader: async ({ context }) => {
    await context.queryClient.ensureQueryData(chatsQueryOptions())
  },
  component: ChatPicker,
})

function ChatPicker() {
  useLocale()
  const router = useRouter()
  const { pick } = Route.useSearch()
  const { session } = Route.useRouteContext()
  const { data: chats } = useQuery(chatsQueryOptions())

  useEffect(() => {
    if (pick) return
    const chatIid = lastChatStorage.get()
    if (chatIid && chats?.some((chat) => chat.chat_iid === chatIid)) {
      void router.navigate({
        to: '/chats/$chatIid',
        params: { chatIid },
        replace: true,
      })
    }
  }, [router, pick, chats])

  return (
    <section className="grid gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">{t`Your chats`}</h1>
        <SyncChatsButton />
      </div>
      {chats?.length ? (
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {chats.map((chat) => (
            <li key={chat.chat_iid}>
              <Link
                to="/chats/$chatIid"
                params={{ chatIid: chat.chat_iid }}
                className="flex h-full items-center gap-3 rounded-xl border bg-card p-4 hover:bg-accent"
              >
                <ChatAvatar chat={chat} />
                <div className="min-w-0">
                  <p className="truncate font-medium">{chat.title}</p>
                  {chat.username && (
                    <p className="truncate text-sm text-muted-foreground">
                      @{chat.username}
                    </p>
                  )}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted-foreground">{t`No chats are available. Sync chats to refresh the list.`}</p>
      )}
      <div className="flex flex-wrap gap-2">
        <Link
          to="/federations"
          className={buttonVariants({ variant: 'outline' })}
        >{t`Federations`}</Link>
        {session.is_operator && (
          <Link
            to="/operator"
            className={buttonVariants({ variant: 'outline' })}
          >{t`Operator`}</Link>
        )}
      </div>
    </section>
  )
}
