import { useQuery } from '@tanstack/react-query'
import { t } from 'ttag'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { Button } from '@/components/ui/button'
import { Loading } from '@/components/ui/loading'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { noteSettingsQueryOptions, useUpdateNoteSettingsMutation } from './api'
import { NotesBackLink } from './back-link'

export function NoteSettings({
  chatIid,
  canChangeInfo,
}: {
  chatIid: string
  canChangeInfo: boolean
}) {
  useLocale()
  const settings = useQuery(noteSettingsQueryOptions(chatIid))
  const update = useUpdateNoteSettingsMutation(chatIid)

  return (
    <section className="grid gap-4 rounded-lg border p-4">
      <NotesBackLink chatIid={chatIid} />
      <h2 className="text-xl font-semibold">{t`Note settings`}</h2>
      {settings.isPending && <Loading text={t`Loading note settings…`} />}
      {settings.isError && (
        <div className="grid gap-2">
          <p role="alert" className="text-sm text-destructive">
            {getApiErrorMessage(
              settings.error,
              t`Could not load note settings.`,
            )}
          </p>
          <Button
            type="button"
            size="sm"
            variant="outline"
            className="w-fit"
            onClick={() => void settings.refetch()}
          >{t`Retry`}</Button>
        </div>
      )}
      {settings.data && (
        <div className="flex items-center justify-between gap-4 rounded-md border p-4">
          <div>
            <label
              htmlFor="private-notes"
              className="font-medium"
            >{t`Private message notes`}</label>
            <p
              id="private-notes-description"
              className="text-sm text-muted-foreground"
            >{t`Send notes in a private message.`}</p>
          </div>
          <Switch
            nativeButton
            id="private-notes"
            aria-describedby="private-notes-description"
            checked={settings.data.enabled}
            disabled={!canChangeInfo || update.isPending}
            onCheckedChange={(enabled) => {
              if (canChangeInfo) update.mutate(enabled)
            }}
          />
        </div>
      )}
    </section>
  )
}
