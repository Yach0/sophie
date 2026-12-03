import { Link, createFileRoute } from '@tanstack/react-router'
import { t } from 'ttag'
import { Badge } from '@/components/ui/badge'
import { chatModules } from '@/features/chats/modules'
import { SyncChatsButton } from '@/features/chats/sync-button'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_authed/chats/$chatIid/')({
  component: ChatOverview,
})

function ChatOverview() {
  useLocale()
  const { chat, permissions } = Route.useRouteContext()
  if (!chat) return null

  const roles = {
    operator: t`Operator`,
    owner: t`Owner`,
    admin: t`Administrator`,
    member: t`Member`,
    restricted: t`Restricted`,
    left: t`Left`,
    banned: t`Banned`,
  }

  return (
    <div className="grid gap-5">
      <section className="grid gap-4 rounded-xl border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-semibold">{t`Chat details`}</h2>
          <SyncChatsButton chatIid={chat.chat_iid} />
        </div>
        <dl className="grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-2 text-sm">
          <dt className="text-muted-foreground">{t`Telegram chat ID`}</dt>
          <dd className="font-mono">{chat.chat_tid}</dd>
          {chat.username && (
            <>
              <dt className="text-muted-foreground">{t`Username`}</dt>
              <dd>@{chat.username}</dd>
            </>
          )}
          <dt className="text-muted-foreground">{t`Your role`}</dt>
          <dd>
            <Badge variant="secondary">{roles[permissions.role]}</Badge>
          </dd>
        </dl>
      </section>
      <ul className="grid gap-3 sm:grid-cols-2">
        {chatModules()
          .slice(1)
          .map((module) => (
            <li key={module.to}>
              <Link
                to={module.to}
                params={{ chatIid: chat.chat_iid }}
                className="block rounded-xl border bg-card p-4 font-medium hover:bg-accent"
              >
                {module.label}
              </Link>
            </li>
          ))}
      </ul>
    </div>
  )
}
