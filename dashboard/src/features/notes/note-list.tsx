import { IconPlus, IconSettings } from '@tabler/icons-react'
import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'
import { t } from 'ttag'
import { Button, buttonVariants } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Loading } from '@/components/ui/loading'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { notesQueryOptions } from './api'

export function NoteList({
  chatIid,
  canChangeInfo,
}: {
  chatIid: string
  canChangeInfo: boolean
}) {
  useLocale()
  const [search, setSearch] = useState('')
  const notes = useQuery(notesQueryOptions(chatIid))
  const filter = search.trim().replace(/^#/, '').toLowerCase()
  const items = (notes.data?.notes ?? []).flatMap((note) =>
    note.id &&
    (!filter ||
      [...note.names, note.description, note.note_group].some((value) =>
        value?.toLowerCase().includes(filter),
      ))
      ? [{ ...note, id: note.id }]
      : [],
  )

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-semibold">{t`Notes`}</h2>
        <div className="flex gap-2">
          <Link
            to="/chats/$chatIid/notes/settings"
            params={{ chatIid }}
            className={buttonVariants({ variant: 'outline', size: 'icon-sm' })}
            aria-label={t`Note settings`}
            activeProps={{ className: 'border-primary text-primary' }}
          >
            <IconSettings aria-hidden="true" />
          </Link>
          {canChangeInfo ? (
            <Link
              to="/chats/$chatIid/notes/create"
              params={{ chatIid }}
              className={buttonVariants({ size: 'sm' })}
            >
              <IconPlus aria-hidden="true" />
              {t`New note`}
            </Link>
          ) : (
            <Button disabled size="sm">
              <IconPlus aria-hidden="true" />
              {t`New note`}
            </Button>
          )}
        </div>
      </div>
      <Input
        type="search"
        placeholder={t`Search notes`}
        aria-label={t`Search notes`}
        value={search}
        onChange={(event) => setSearch(event.currentTarget.value)}
      />
      {notes.isPending && <Loading text={t`Loading notes…`} />}
      {notes.isError && (
        <div className="grid gap-2 text-sm">
          <p role="alert" className="text-destructive">
            {getApiErrorMessage(notes.error, t`Could not load notes.`)}
          </p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="w-fit"
            onClick={() => void notes.refetch()}
          >
            {t`Retry`}
          </Button>
        </div>
      )}
      {notes.data &&
        (items.length ? (
          <ul className="divide-y rounded-lg border">
            {items.map((note) => (
              <li key={note.id}>
                <Link
                  to="/chats/$chatIid/notes/$noteId"
                  params={{ chatIid, noteId: note.id }}
                  preload={false}
                  className="block rounded-md px-3 py-2.5 hover:bg-muted"
                  activeProps={{ className: 'bg-primary/10 text-primary' }}
                >
                  <span className="block font-medium wrap-anywhere">
                    {note.names.join(', ') || t`Untitled note`}
                  </span>
                  {note.description && (
                    <span className="block truncate text-sm text-muted-foreground">
                      {note.description}
                    </span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="rounded-lg border border-dashed p-4 text-sm text-muted-foreground">
            {filter
              ? t`No notes match your search.`
              : t`There are no notes in this chat yet.`}
          </p>
        ))}
    </div>
  )
}
