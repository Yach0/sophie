import { createFileRoute } from '@tanstack/react-router'
import { validateLogsSearch } from '@/features/logging/logs'
import { LogsPanel } from '@/features/logging/logs-panel'

export const Route = createFileRoute('/_authed/chats/$chatIid/logging')({
  validateSearch: validateLogsSearch,
  component: Page,
})

function Page() {
  const context = Route.useRouteContext()
  const chat = context.chat
  const permissions = context.permissions
  const { page, limit } = Route.useSearch()
  const navigate = Route.useNavigate()
  if (!chat || !permissions) return null
  return (
    <LogsPanel
      chatIid={chat.chat_iid}
      page={page}
      limit={limit}
      onPageChange={(nextPage) =>
        void navigate({ search: { page: nextPage, limit } })
      }
    />
  )
}
