import { createFileRoute } from '@tanstack/react-router'
import { NoteSettings } from '@/features/notes/note-settings'

export const Route = createFileRoute('/_authed/chats/$chatIid/notes/settings')({
  component: Page,
})

function Page() {
  const context = Route.useRouteContext()
  const chat = context.chat
  const permissions = context.permissions
  if (!chat || !permissions) return null
  return (
    <NoteSettings
      key={chat.chat_iid}
      chatIid={chat.chat_iid}
      canChangeInfo={permissions.canChangeInfo}
    />
  )
}
