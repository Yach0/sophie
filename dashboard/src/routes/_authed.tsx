import { Outlet, createFileRoute } from '@tanstack/react-router'
import { requireSession } from '@/features/auth/guards'
import { AppShell } from '@/features/chats/app-shell'

export const Route = createFileRoute('/_authed')({
  beforeLoad: async ({ context, location }) => ({
    session: await requireSession(context.queryClient, location.href),
  }),
  component: Workspace,
})

function Workspace() {
  const { session } = Route.useRouteContext()
  return (
    <AppShell session={session}>
      <Outlet />
    </AppShell>
  )
}
