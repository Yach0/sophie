import { useQueryClient } from '@tanstack/react-query'
import { useId, useState } from 'react'
import { toast } from 'sonner'
import { t } from 'ttag'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { components } from '@/lib/api-schema'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
import {
  chatParams,
  LoadError,
  ModuleLoading,
  mutationError,
  panelClass,
  ReadOnlyBanner,
} from '../shared'
import type { ModuleProps } from '../shared'

type Lockable = components['schemas']['LockableResponse']
type LockItem = components['schemas']['LockableItem']

function lockGroups(
  catalog: Lockable,
  locked: Array<string>,
): Array<{ title: string; items: Array<LockItem> }> {
  const groups = [
    { title: t`Content`, items: catalog.content_types },
    { title: t`Message entities`, items: catalog.entity_types },
    { title: t`Forwards`, items: catalog.forward_types },
    { title: t`Text patterns`, items: catalog.text_pattern_types },
    { title: t`Stickers`, items: catalog.sticker_types },
    { title: t`Special types`, items: catalog.special_types },
    {
      title: t`Languages`,
      items: Object.entries(catalog.supported_languages).map(
        ([code, description]) => ({ type: 'language:' + code, description }),
      ),
    },
  ]
  const known = new Set(
    groups.flatMap(({ items }) => items.map(({ type }) => type)),
  )
  return [
    ...groups,
    {
      title: t`Other enabled locks`,
      items: locked
        .filter((type) => !known.has(type))
        .map((type) => ({ type, description: '' })),
    },
  ]
}

export function Locks({ chatIid, canEdit }: ModuleProps) {
  useLocale()
  const [search, setSearch] = useState('')
  const [confirmUnlock, setConfirmUnlock] = useState(false)
  const sectionId = useId()
  const queryClient = useQueryClient()
  const options = $api.queryOptions(
    'get',
    '/v1/chats/{chat_iid}/locks',
    chatParams(chatIid),
  )
  const query = $api.useQuery(
    'get',
    '/v1/chats/{chat_iid}/locks',
    chatParams(chatIid),
  )
  const catalog = $api.useQuery('get', '/v1/catalog/lockable')
  const update = $api.useMutation('put', '/v1/chats/{chat_iid}/locks', {
    onMutate: async ({ body }) => {
      await queryClient.cancelQueries({ queryKey: options.queryKey })
      const previous = queryClient.getQueryData(options.queryKey)
      queryClient.setQueryData(options.queryKey, body)
      return previous
    },
    onError: (error, _variables, previous) => {
      queryClient.setQueryData(options.queryKey, previous)
      mutationError(error, t`Could not update locks.`)
    },
    onSuccess: (result) => {
      queryClient.setQueryData(options.queryKey, result)
      setConfirmUnlock(false)
      toast.success(t`Locks updated.`)
    },
  })
  const locked = query.data?.locked ?? []
  const active = new Set(locked)
  const disabled = !canEdit || update.isPending
  const term = search.trim().toLocaleLowerCase()
  const groups = catalog.data
    ? lockGroups(catalog.data, locked)
        .map(({ title, items }) => ({
          title,
          items: items.filter(({ type, description }) =>
            `${type} ${description}`.toLocaleLowerCase().includes(term),
          ),
        }))
        .filter(({ items }) => items.length > 0)
    : []
  const error = (!query.data && query.error) || (!catalog.data && catalog.error)

  function save(next: Array<string>) {
    if (!disabled)
      update.mutate({ ...chatParams(chatIid), body: { locked: next } })
  }

  return (
    <div className="grid gap-4">
      {!canEdit && <ReadOnlyBanner permission="canChangeInfo" />}
      {error ? (
        <LoadError
          error={error}
          retry={() => {
            if (!query.data) void query.refetch()
            if (!catalog.data) void catalog.refetch()
          }}
        />
      ) : !query.data || !catalog.data ? (
        <ModuleLoading />
      ) : (
        <div className={panelClass}>
          <div className="flex flex-wrap items-end gap-3">
            <label className="grid min-w-44 grow gap-2 text-sm font-medium">
              {t`Search lock types`}
              <Input
                type="search"
                value={search}
                disabled={!canEdit}
                onChange={(event) => setSearch(event.target.value)}
              />
            </label>
            <Button
              type="button"
              variant="destructive"
              disabled={disabled || !locked.length}
              onClick={() => setConfirmUnlock(true)}
            >{t`Unlock all`}</Button>
          </div>
          {!locked.length && (
            <p className="text-sm text-muted-foreground">{t`No locks are active.`}</p>
          )}
          {!groups.length && (
            <p className="text-sm text-muted-foreground">
              {term
                ? t`No lock types match your search.`
                : t`No lock types are available.`}
            </p>
          )}
          {groups.map(({ title, items }, index) => (
            <section
              key={title}
              aria-labelledby={`${sectionId}-group-${index}`}
              className="grid gap-2"
            >
              <h3
                id={`${sectionId}-group-${index}`}
                className="text-sm font-semibold"
              >
                {title}
              </h3>
              <ul className="divide-y rounded-lg border">
                {items.map(({ type, description }) => (
                  <li
                    key={type}
                    className="flex items-center justify-between gap-3 px-3 py-2"
                  >
                    <div className="min-w-0 break-words text-sm">
                      <label
                        htmlFor={`${sectionId}-${index}-${type}`}
                        className="font-medium"
                      >
                        {type}
                      </label>
                      {description && (
                        <p className="text-muted-foreground">{description}</p>
                      )}
                    </div>
                    <Switch
                      id={`${sectionId}-${index}-${type}`}
                      checked={active.has(type)}
                      disabled={disabled}
                      onCheckedChange={(checked) =>
                        save(
                          checked
                            ? [...locked, type]
                            : locked.filter((item) => item !== type),
                        )
                      }
                    />
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
      <ConfirmDialog
        open={confirmUnlock && canEdit}
        onOpenChange={setConfirmUnlock}
        title={t`Unlock all message types?`}
        description={t`This turns off every lock in this chat.`}
        confirmLabel={t`Unlock all`}
        onConfirm={() => save([])}
        pending={update.isPending}
        destructive
      />
    </div>
  )
}
