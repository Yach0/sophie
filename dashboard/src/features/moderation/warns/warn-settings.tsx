import { useForm, useStore } from '@tanstack/react-form'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo } from 'react'
import { toast } from 'sonner'
import { t } from 'ttag'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { components } from '@/lib/api-schema'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import {
  ActionBuilder,
  actionPayload,
  simpleActionOption,
  toDraft,
} from '../action-fields'
import type { ActionOption } from '../action-fields'
import {
  filterActionCatalogOptions,
  isFiltersUnavailable,
} from '../filter-action-catalog'
import {
  chatParams,
  DirtyGuard,
  FormError,
  LoadError,
  ModuleLoading,
  mutationError,
  panelClass,
} from '../shared'

type Settings = components['schemas']['WarnSettingsResponse']
const endpoint = '/v1/chats/{chat_iid}/warns/settings'
const maxActions = 2

// The generic catalog lacks warning capabilities and action schemas.
const warnFallback: Record<string, string | null> = {
  ai_text: 'prompt',
  ban_user: null,
  delmsg: null,
  kick_user: null,
  mute_user: null,
  reply: 'text',
  send_note: 'notename',
  send_rules: null,
}

export function WarnSettings({ chatIid }: { chatIid: string }) {
  useLocale()
  const query = $api.useQuery('get', endpoint, chatParams(chatIid))
  const catalog = useQuery(filterActionCatalogOptions())
  const fallback = $api.useQuery('get', '/v1/catalog/actions', undefined, {
    enabled: isFiltersUnavailable(catalog.error),
  })
  const actions = useMemo(() => {
    if (catalog.data)
      return catalog.data.actions.filter(({ allow_warns }) => allow_warns)
    return fallback.data?.actions
      .filter(({ name }) => Object.hasOwn(warnFallback, name))
      .map((action) => {
        const field = warnFallback[action.name]
        return field
          ? {
              ...action,
              data_schema: {
                properties: { [field]: { type: 'string' } },
                required: field === 'text' ? [] : [field],
              },
            }
          : simpleActionOption(action)
      })
  }, [catalog.data, fallback.data])
  const error =
    (!query.data && query.error) ||
    (!actions &&
      (fallback.error ??
        (isFiltersUnavailable(catalog.error) ? null : catalog.error)))

  return (
    <section className={panelClass}>
      <h3 className="font-semibold">{t`Warning settings`}</h3>
      {error ? (
        <LoadError
          error={error}
          retry={() => {
            if (!query.data) void query.refetch()
            if (!actions) {
              if (isFiltersUnavailable(catalog.error)) void fallback.refetch()
              else void catalog.refetch()
            }
          }}
        />
      ) : query.data && actions ? (
        <SettingsForm
          chatIid={chatIid}
          settings={query.data}
          catalog={actions}
        />
      ) : (
        <ModuleLoading />
      )}
    </section>
  )
}

function warnValues(settings: Settings, catalog: Array<ActionOption>) {
  return {
    maxWarns: String(settings.max_warns),
    expirationSeconds: String(settings.expiration_seconds ?? ''),
    eachWarn: settings.on_each_warn_actions.map((action) =>
      toDraft(action, catalog),
    ),
    maxWarn: settings.on_max_warn_actions.map((action) =>
      toDraft(action, catalog),
    ),
  }
}

function SettingsForm({
  chatIid,
  settings,
  catalog,
}: {
  chatIid: string
  settings: Settings
  catalog: Array<ActionOption>
}) {
  useLocale()
  const client = useQueryClient()
  const queryKey = $api.queryOptions(
    'get',
    endpoint,
    chatParams(chatIid),
  ).queryKey
  const save = $api.useMutation('patch', endpoint, {
    onMutate: () => client.cancelQueries({ queryKey }),
    onError: (error) =>
      mutationError(error, t`Could not update warning settings.`),
  })
  const form = useForm({
    defaultValues: warnValues(settings, catalog),
    validators: {
      onSubmit: ({ value, formApi }) => {
        if (
          !z.int().min(2).max(10_000).safeParse(Number(value.maxWarns)).success
        )
          return t`Enter a warning limit from 2 to 10,000.`
        if (
          value.expirationSeconds &&
          !z
            .int()
            .min(60)
            .max(315_360_000)
            .safeParse(Number(value.expirationSeconds)).success
        )
          return t`Enter an expiration from 60 to 315,360,000 seconds, or leave it blank.`
        for (const scope of ['eachWarn', 'maxWarn'] as const) {
          if (formApi.getFieldMeta(scope)?.isDefaultValue) continue
          const actions = value[scope]
          if (
            !z
              .array(z.object({ name: z.string().min(1) }))
              .max(maxActions)
              .safeParse(actions).success
          )
            return t`Choose up to two actions for each warning event.`
          try {
            actions.forEach((action) => actionPayload(action, catalog))
          } catch (error) {
            if (error instanceof Error) return error.message
            throw error
          }
        }
      },
    },
    onSubmit: async ({ value, formApi }) => {
      try {
        const updated = await save.mutateAsync({
          ...chatParams(chatIid),
          body: {
            max_warns: formApi.getFieldMeta('maxWarns')?.isDefaultValue
              ? undefined
              : Number(value.maxWarns),
            expiration_seconds: formApi.getFieldMeta('expirationSeconds')
              ?.isDefaultValue
              ? undefined
              : value.expirationSeconds
                ? Number(value.expirationSeconds)
                : null,
            on_each_warn_actions: formApi.getFieldMeta('eachWarn')
              ?.isDefaultValue
              ? undefined
              : value.eachWarn.map((action) => actionPayload(action, catalog)),
            on_max_warn_actions: formApi.getFieldMeta('maxWarn')?.isDefaultValue
              ? undefined
              : value.maxWarn.map((action) => actionPayload(action, catalog)),
          },
        })
        formApi.reset(warnValues(updated, catalog))
        client.setQueryData(queryKey, updated)
        await client.invalidateQueries({
          queryKey: ['warns-by-user', chatIid],
        })
        toast.success(t`Warning settings saved.`)
      } catch {
        // The mutation reports errors and the form retains the draft.
      }
    },
  })
  const dirty = useStore(form.store, (state) => !state.isDefaultValue)
  const busy =
    useStore(form.store, (state) => state.isSubmitting) || save.isPending

  return (
    <form
      className="grid gap-4"
      onSubmit={(event) => {
        event.preventDefault()
        void form.handleSubmit()
      }}
      noValidate
    >
      <DirtyGuard dirty={dirty} />
      <form.Field name="maxWarns">
        {(field) => (
          <label className="grid gap-2 text-sm font-medium">
            {t`Warning limit`}
            <Input
              type="number"
              min={2}
              max={10_000}
              value={field.state.value}
              disabled={busy}
              onChange={(event) => field.handleChange(event.target.value)}
            />
          </label>
        )}
      </form.Field>
      <form.Field name="expirationSeconds">
        {(field) => (
          <label className="grid gap-2 text-sm font-medium">
            {t`Expiration in seconds`}
            <Input
              type="number"
              min={60}
              max={315_360_000}
              value={field.state.value}
              disabled={busy}
              onChange={(event) => field.handleChange(event.target.value)}
            />
            <span className="text-muted-foreground">{t`Leave blank to keep warnings indefinitely.`}</span>
          </label>
        )}
      </form.Field>
      <form.Field name="eachWarn">
        {(field) => (
          <fieldset className="grid gap-2 border-t pt-2">
            <legend className="pr-2 text-sm font-medium">{t`On each warning`}</legend>
            <ActionBuilder
              actions={field.state.value}
              catalog={catalog}
              maxActions={maxActions}
              disabled={busy}
              onChange={field.handleChange}
            />
          </fieldset>
        )}
      </form.Field>
      <form.Field name="maxWarn">
        {(field) => (
          <fieldset className="grid gap-2 border-t pt-2">
            <legend className="pr-2 text-sm font-medium">{t`At the warning limit`}</legend>
            <ActionBuilder
              actions={field.state.value}
              catalog={catalog}
              maxActions={maxActions}
              disabled={busy}
              onChange={field.handleChange}
            />
          </fieldset>
        )}
      </form.Field>
      {!catalog.length && (
        <p className="text-sm text-muted-foreground">{t`No warning actions are available.`}</p>
      )}
      <form.Subscribe selector={(state) => state.errors}>
        {(errors) => <FormError errors={errors} />}
      </form.Subscribe>
      <Button
        className="w-fit"
        type="submit"
        disabled={busy || !dirty}
      >{t`Save settings`}</Button>
    </form>
  )
}
