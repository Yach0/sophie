import { useIsMutating, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { t } from 'ttag'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Loading } from '@/components/ui/loading'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
import {
  disableableCommandsQueryOptions,
  disabledCommandsQueryOptions,
  useUpdateDisabledCommandsMutation,
} from './api'

type BulkAction = 'enable' | 'disable'

export function CommandSettings({
  chatIid,
  canChangeInfo,
}: {
  chatIid: string
  canChangeInfo: boolean
}) {
  useLocale()
  const [search, setSearch] = useState('')
  const [bulkAction, setBulkAction] = useState<BulkAction | null>(null)
  const catalog = useQuery(disableableCommandsQueryOptions())
  const settingsOptions = disabledCommandsQueryOptions(chatIid)
  const settings = useQuery(settingsOptions)
  const update = useUpdateDisabledCommandsMutation(chatIid)
  const pending =
    useIsMutating({ mutationKey: settingsOptions.queryKey, exact: true }) > 0
  const locked = !canChangeInfo || pending
  const commands = catalog.data?.disableable ?? []
  const disabled = new Set(settings.data?.disabled)
  const disabledCommands = commands.filter((command) => disabled.has(command))
  const filter = search.trim().replace(/^\//, '').toLowerCase()
  const visibleCommands = commands.filter((command) =>
    command.toLowerCase().includes(filter),
  )
  const error = catalog.error ?? settings.error

  function updateCommands(nextDisabled: Array<string>): void {
    if (!locked && catalog.data && settings.data) update.mutate(nextDisabled)
  }

  return (
    <section className="grid gap-4">
      <h2 className="text-xl font-semibold">{t`Command settings`}</h2>
      {!canChangeInfo && (
        <p className="rounded-md border bg-muted px-4 py-3 text-sm">
          {t`Read-only. You need permission to change chat info to manage commands.`}
        </p>
      )}
      {error && (
        <div className="flex flex-wrap items-center gap-3">
          <p role="alert" className="text-sm text-destructive">
            {getApiErrorMessage(error, t`Could not load command settings.`)}
          </p>
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              if (catalog.error) void catalog.refetch()
              if (settings.error) void settings.refetch()
            }}
          >{t`Retry`}</Button>
        </div>
      )}
      {!error && (catalog.isPending || settings.isPending) && (
        <Loading text={t`Loading commands…`} />
      )}
      {catalog.data && settings.data && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Input
              type="search"
              className="w-full sm:max-w-64"
              aria-label={t`Search commands`}
              placeholder={t`Search commands`}
              value={search}
              onChange={(event) => setSearch(event.currentTarget.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={locked || disabled.size === 0}
                onClick={() => setBulkAction('enable')}
              >
                {t`Enable all`}
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={locked || disabledCommands.length === commands.length}
                onClick={() => setBulkAction('disable')}
              >
                {t`Disable all`}
              </Button>
            </div>
          </div>
          {visibleCommands.length ? (
            <ul className="divide-y rounded-lg border">
              {visibleCommands.map((command) => (
                <li key={command}>
                  <label className="flex items-center justify-between gap-3 px-4 py-3">
                    <code>/{command}</code>
                    <Switch
                      nativeButton
                      checked={!disabled.has(command)}
                      disabled={locked}
                      onCheckedChange={(enabled) => {
                        const nextDisabled = new Set(disabled)
                        if (enabled) nextDisabled.delete(command)
                        else nextDisabled.add(command)
                        updateCommands([...nextDisabled])
                      }}
                    />
                  </label>
                </li>
              ))}
            </ul>
          ) : (
            <p className="rounded-lg border border-dashed p-6 text-center text-muted-foreground">
              {commands.length
                ? t`No commands match your search.`
                : t`No commands are available.`}
            </p>
          )}
        </>
      )}
      <ConfirmDialog
        open={bulkAction !== null && canChangeInfo}
        onOpenChange={(open) => {
          if (!open) setBulkAction(null)
        }}
        title={
          bulkAction === 'disable'
            ? t`Disable all commands?`
            : t`Enable all commands?`
        }
        description={
          bulkAction === 'disable'
            ? t`Disable every command listed in this module for this chat.`
            : t`Enable every command listed in this module for this chat.`
        }
        confirmLabel={bulkAction === 'disable' ? t`Disable all` : t`Enable all`}
        destructive={bulkAction === 'disable'}
        onConfirm={() => {
          if (bulkAction === null) return
          updateCommands(bulkAction === 'disable' ? commands : [])
          setBulkAction(null)
        }}
      />
    </section>
  )
}
