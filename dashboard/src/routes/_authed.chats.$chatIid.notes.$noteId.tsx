import { createFileRoute } from '@tanstack/react-router'
import { NoteDetail } from '@/features/notes/note-detail'

export const Route = createFileRoute('/_authed/chats/$chatIid/notes/$noteId')({
  component: Page,
})

function Page() {
  const context = Route.useRouteContext()
  const chat = context.chat
  const permissions = context.permissions
  const { noteId } = Route.useParams()
  if (!chat || !permissions) return null
  return (
    <NoteDetail
      chatIid={chat.chat_iid}
      noteId={noteId}
      canChangeInfo={permissions.canChangeInfo}
    />
  )
}
