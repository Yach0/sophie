import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { notesQueryOptions } from '@/features/notes/api'
import { NoteEditor } from '@/features/notes/note-editor'

export const Route = createFileRoute('/_authed/chats/$chatIid/notes/create')({
  component: Page,
})

function Page() {
  const context = Route.useRouteContext()
  const chat = context.chat
  const permissions = context.permissions
  const { chatIid } = Route.useParams()
  const notes = useQuery({
    ...notesQueryOptions(chatIid),
    enabled: Boolean(chat && permissions),
  })
  if (!chat || !permissions) return null
  return (
    <NoteEditor
      key={chat.chat_iid}
      chatIid={chat.chat_iid}
      canChangeInfo={permissions.canChangeInfo}
      resolvedMedia={notes.data?.resolved_media}
    />
  )
}
