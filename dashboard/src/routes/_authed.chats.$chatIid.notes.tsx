import { Outlet, createFileRoute, useMatches } from '@tanstack/react-router'
import { t } from 'ttag'
import { NoteList } from '@/features/notes/note-list'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_authed/chats/$chatIid/notes')({
  component: NotesLayout,
})

function NotesLayout() {
  useLocale()
  const context = Route.useRouteContext()
  const chat = context.chat
  const permissions = context.permissions
  const isList = useMatches({
    select: (matches) =>
      matches.at(-1)?.routeId === '/_authed/chats/$chatIid/notes/',
  })
  if (!chat || !permissions) return null

  return (
    <section className="grid gap-4">
      {!permissions.canChangeInfo && (
        <p className="rounded-md border bg-muted px-4 py-3 text-sm">
          {t`Read-only. You need permission to change chat info to manage notes.`}
        </p>
      )}
      <div className="grid items-start gap-4 md:grid-cols-[minmax(14rem,1fr)_minmax(0,2fr)]">
        <aside
          className={isList ? 'min-w-0' : 'hidden min-w-0 md:block'}
          aria-label={t`Note list`}
        >
          <NoteList
            key={chat.chat_iid}
            chatIid={chat.chat_iid}
            canChangeInfo={permissions.canChangeInfo}
          />
        </aside>
        <div className="min-w-0">
          <Outlet />
        </div>
      </div>
    </section>
  )
}
