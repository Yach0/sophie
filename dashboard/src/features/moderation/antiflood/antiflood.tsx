import { useForm, useStore } from '@tanstack/react-form'
import { useQueryClient } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { toast } from 'sonner'
import { t } from 'ttag'
import { z } from 'zod'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { components } from '@/lib/api-schema'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
import {
  ActionFields,
  actionPayload,
  simpleActionOption,
  toDraft,
} from '../action-fields'
import type { ActionDraft, ActionOption } from '../action-fields'
import {
  chatParams,
  DirtyGuard,
  FormError,
  LoadError,
  ModuleLoading,
  mutationError,
  NativeSelect,
  panelClass,
  ReadOnlyBanner,
} from '../shared'
import type { ModuleProps } from '../shared'

type Settings = components['schemas']['AntifloodSettingsResponse']
const endpoint = '/v1/chats/{chat_iid}/antiflood'

export function Antiflood({ chatIid, canEdit }: ModuleProps) {
  useLocale()
  const query = $api.useQuery('get', endpoint, chatParams(chatIid), {
    enabled: canEdit,
  })
  const catalog = $api.useQuery('get', '/v1/catalog/actions/flood', undefined, {
    enabled: canEdit,
  })
  if (!canEdit)
    return <ReadOnlyBanner permission="canRestrictMembers" restrictedRead />
  const error = (!query.data && query.error) || (!catalog.data && catalog.error)
  if (error)
    return (
      <LoadError
        error={error}
        retry={() => {
          if (!query.data) void query.refetch()
          if (!catalog.data) void catalog.refetch()
        }}
      />
    )
  if (!query.data || !catalog.data) return <ModuleLoading />
  return (
    <AntifloodForm
      chatIid={chatIid}
      settings={query.data}
      options={catalog.data.actions}
    />
  )
}

function floodValues(settings: Settings, catalog: Array<ActionOption>) {
  return {
    enabled: settings.enabled,
    messageCount: String(settings.message_count),
    action: settings.actions[0]
      ? toDraft(settings.actions[0], catalog)
      : (null as ActionDraft | null),
  }
}

function AntifloodForm({
  chatIid,
  settings,
  options,
}: {
  chatIid: string
  settings: Settings
  options: Array<components['schemas']['ActionInfo']>
}) {
  useLocale()
  const [resetOpen, setResetOpen] = useState(false)
  const queryClient = useQueryClient()
  const queryKey = $api.queryOptions(
    'get',
    endpoint,
    chatParams(chatIid),
  ).queryKey
  const catalog = useMemo(() => options.map(simpleActionOption), [options])
  const defaults = useMemo(
    () => floodValues(settings, catalog),
    [settings, catalog],
  )

  const save = $api.useMutation('put', endpoint, {
    onMutate: () => queryClient.cancelQueries({ queryKey }),
    onError: (error) =>
      mutationError(error, t`Could not save antiflood settings.`),
  })
  const reset = $api.useMutation('delete', endpoint, {
    onMutate: () => queryClient.cancelQueries({ queryKey }),
    onError: (error) =>
      mutationError(error, t`Could not reset antiflood settings.`),
  })
  const form = useForm({
    defaultValues: defaults,
    validators: {
      onSubmit: ({ value }) => {
        if (
          !z.int().min(1).max(100).safeParse(Number(value.messageCount)).success
        )
          return t`Enter a message limit from 1 to 100.`
        try {
          if (value.action) actionPayload(value.action, catalog)
        } catch (error) {
          if (error instanceof Error) return error.message
          throw error
        }
      },
    },
    onSubmit: async ({ value, formApi }) => {
      try {
        const result = await save.mutateAsync({
          ...chatParams(chatIid),
          body: {
            enabled: value.enabled,
            message_count: Number(value.messageCount),
            actions: value.action ? [actionPayload(value.action, catalog)] : [],
          },
        })
        formApi.reset(floodValues(result, catalog))
        queryClient.setQueryData(queryKey, result)
        toast.success(t`Antiflood settings saved.`)
      } catch {
        // The mutation reports errors and the form retains the draft.
      }
    },
  })
  const dirty = useStore(form.store, (state) => !state.isDefaultValue)
  const busy =
    useStore(form.store, (state) => state.isSubmitting) ||
    save.isPending ||
    reset.isPending

  function clear() {
    if (busy) return
    reset.mutate(chatParams(chatIid), {
      onSuccess: () => {
        const cleared: Settings = {
          ...settings,
          enabled: false,
          message_count: 5,
          actions: [],
        }
        form.reset(floodValues(cleared, catalog))
        queryClient.setQueryData(queryKey, cleared)
        setResetOpen(false)
        toast.success(t`Antiflood settings reset.`)
      },
    })
  }

  return (
    <form
      className={panelClass}
      onSubmit={(event) => {
        event.preventDefault()
        void form.handleSubmit()
      }}
      noValidate
    >
      <DirtyGuard dirty={dirty} />
      <form.Field name="enabled">
        {(field) => (
          <div className="flex items-center justify-between gap-3">
            <label
              htmlFor="antiflood-enabled"
              className="font-medium"
            >{t`Enable antiflood`}</label>
            <Switch
              id="antiflood-enabled"
              checked={field.state.value}
              disabled={busy}
              onCheckedChange={field.handleChange}
            />
          </div>
        )}
      </form.Field>
      <form.Field name="messageCount">
        {(field) => (
          <label className="grid gap-2 text-sm font-medium">
            {t`Message limit`}
            <Input
              type="number"
              min={1}
              max={100}
              value={field.state.value}
              disabled={busy}
              onChange={(event) => field.handleChange(event.target.value)}
            />
          </label>
        )}
      </form.Field>
      <form.Field name="action">
        {(field) => (
          <div className="grid gap-3">
            <label className="grid gap-2 text-sm font-medium">
              {t`Flood action`}
              <NativeSelect
                value={field.state.value?.name ?? ''}
                disabled={busy}
                onChange={(event) => {
                  const name = event.target.value
                  field.handleChange(name ? toDraft({ name }, catalog) : null)
                }}
              >
                <option value="">{t`No action selected`}</option>
                {field.state.value &&
                  !catalog.some(
                    ({ name }) => name === field.state.value?.name,
                  ) && (
                    <option value={field.state.value.name}>
                      {field.state.value.name}
                    </option>
                  )}
                {catalog.map(({ name, title }) => (
                  <option key={name} value={name}>
                    {title}
                  </option>
                ))}
              </NativeSelect>
            </label>
            {field.state.value && (
              <ActionFields
                action={field.state.value}
                catalog={catalog}
                disabled={busy}
                onChange={field.handleChange}
              />
            )}
            {!catalog.length && (
              <p className="text-sm text-muted-foreground">{t`No flood actions are available.`}</p>
            )}
          </div>
        )}
      </form.Field>
      <form.Subscribe selector={(state) => state.errors}>
        {(errors) => <FormError errors={errors} />}
      </form.Subscribe>
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          disabled={busy || !dirty}
        >{t`Save settings`}</Button>
        <Button
          type="button"
          variant="destructive"
          disabled={busy}
          onClick={() => setResetOpen(true)}
        >{t`Reset antiflood`}</Button>
      </div>
      <ConfirmDialog
        open={resetOpen}
        onOpenChange={setResetOpen}
        title={t`Reset antiflood settings?`}
        description={t`This turns off antiflood and restores its default settings.`}
        confirmLabel={t`Reset antiflood`}
        pending={busy}
        destructive
        onConfirm={clear}
      />
    </form>
  )
}
