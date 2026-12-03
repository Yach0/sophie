import { useQuery } from '@tanstack/react-query'
import { t } from 'ttag'
import { Button } from '@/components/ui/button'
import { Loading } from '@/components/ui/loading'
import { getApiErrorMessage, isApiErrorStatus } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { noteQueryOptions, notesQueryOptions } from './api'
import { NotesBackLink } from './back-link'
import { NoteEditor } from './note-editor'

export function NoteDetail({
  chatIid,
  noteId,
  canChangeInfo,
}: {
  chatIid: string
  noteId: string
  canChangeInfo: boolean
}) {
  useLocale()
  const detail = useQuery(noteQueryOptions(chatIid, noteId))
  const list = useQuery(notesQueryOptions(chatIid))

  if (isApiErrorStatus(detail.error, 404)) {
    return (
      <section className="grid gap-3 rounded-lg border border-dashed p-4">
        <h2 className="text-xl font-semibold">{t`Note not found`}</h2>
        <NotesBackLink chatIid={chatIid} />
      </section>
    )
  }

  return (
    <div className="grid gap-3">
      {detail.isPending && <Loading text={t`Loading note…`} />}
      {detail.isError && (
        <div className="grid gap-2 rounded-lg border p-4">
          {!detail.data && <NotesBackLink chatIid={chatIid} />}
          <p role="alert" className="text-sm text-destructive">
            {getApiErrorMessage(detail.error, t`Could not load the note.`)}
          </p>
          <Button
            type="button"
            variant="outline"
            className="w-fit"
            onClick={() => void detail.refetch()}
          >{t`Retry`}</Button>
        </div>
      )}
      {detail.data && (
        <NoteEditor
          key={chatIid + ':' + noteId}
          chatIid={chatIid}
          canChangeInfo={canChangeInfo}
          existing={{ id: noteId, note: detail.data }}
          resolvedMedia={{
            ...list.data?.resolved_media,
            ...detail.data.resolved_media,
          }}
        />
      )}
    </div>
  )
}
