import { createFileRoute } from '@tanstack/react-router'
import { CommandSettings } from '@/features/disabling/command-settings'

export const Route = createFileRoute('/_authed/chats/$chatIid/disabling')({
  component: Page,
})

function Page() {
  const context = Route.useRouteContext()
  const chat = context.chat
  const permissions = context.permissions
  if (!chat || !permissions) return null
  return (
    <CommandSettings
      key={chat.chat_iid}
      chatIid={chat.chat_iid}
      canChangeInfo={permissions.canChangeInfo}
    />
  )
}
