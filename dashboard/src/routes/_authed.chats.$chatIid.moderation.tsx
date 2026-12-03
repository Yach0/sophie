import { Outlet, createFileRoute, useMatch } from '@tanstack/react-router'
import { ModerationList } from '@/features/moderation/moderation-list'

export const Route = createFileRoute('/_authed/chats/$chatIid/moderation')({
  component: ModerationLayout,
})

function ModerationLayout() {
  const { chat, permissions } = Route.useRouteContext()
  const detail = useMatch({
    from: '/_authed/chats/$chatIid/moderation/$moduleId',
    shouldThrow: false,
  })
  if (!chat) return null

  return (
    <div className="grid items-start gap-5 lg:grid-cols-[17rem_minmax(0,1fr)]">
      <aside className={detail ? 'hidden lg:block' : undefined}>
        <ModerationList chatIid={chat.chat_iid} permissions={permissions} />
      </aside>
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  )
}
