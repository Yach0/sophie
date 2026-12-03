import { createFileRoute } from '@tanstack/react-router'
import { t } from 'ttag'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_authed/chats/$chatIid/notes/')({
  component: NotesIndex,
})

function NotesIndex() {
  useLocale()
  return (
    <p className="hidden rounded-lg border border-dashed p-8 text-center text-muted-foreground md:block">
      {t`Select a note to view it.`}
    </p>
  )
}
