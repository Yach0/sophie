import { Link, Outlet, createFileRoute } from '@tanstack/react-router'
import { useEffect } from 'react'
import { t } from 'ttag'
import { buttonVariants } from '@/components/ui/button'
import { chatsQueryOptions } from '@/features/chats/api'
import { ChatAvatar } from '@/features/chats/chat-avatar'
import { lastChatStorage } from '@/features/chats/last-chat'
import { chatModules } from '@/features/chats/modules'
import { getChatPermissions } from '@/features/chats/permissions'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_authed/chats/$chatIid')({
  beforeLoad: async ({ context, params }) => {
    const chats = await context.queryClient.ensureQueryData(chatsQueryOptions())
    const chat =
      chats.find((candidate) => candidate.chat_iid === params.chatIid) ?? null
    if (!chat) return { chat: null, permissions: null }
    return {
      chat,
      permissions: getChatPermissions(chat, context.session.is_operator),
    }
  },
  component: ChatLayout,
})

function ChatLayout() {
  useLocale()
  const { chat } = Route.useRouteContext()
  const chatIid = chat?.chat_iid

  useEffect(() => {
    if (chatIid) lastChatStorage.set(chatIid)
  }, [chatIid])

  if (!chat) {
    return (
      <section className="grid gap-3">
        <h1 className="text-2xl font-semibold">{t`Chat unavailable`}</h1>
        <p className="text-muted-foreground">{t`This chat does not exist or you do not have access to it.`}</p>
        <Link
          to="/"
          search={{ pick: true }}
          className="w-fit text-primary underline"
        >{t`Go to the chat picker`}</Link>
      </section>
    )
  }

  return (
    <section className="grid gap-5">
      <div className="flex items-center gap-3">
        <ChatAvatar chat={chat} />
        <h1 className="text-2xl font-semibold">{chat.title}</h1>
      </div>
      <nav aria-label={t`Chat modules`} className="flex flex-wrap gap-2">
        {chatModules().map((module) => (
          <Link
            key={module.to}
            to={module.to}
            params={{ chatIid: chat.chat_iid }}
            activeOptions={{ exact: !module.section }}
            activeProps={{ className: 'border-primary text-primary' }}
            className={buttonVariants({ variant: 'outline', size: 'sm' })}
          >
            {module.label}
          </Link>
        ))}
      </nav>
      <Outlet />
    </section>
  )
}
