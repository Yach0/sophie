import { useForm, useStore } from '@tanstack/react-form'
import { useState } from 'react'
import { t } from 'ttag'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { EditorDialog } from '@/shared/ui/editor-dialog'
import { Choice, ConfirmAction, LabeledInput, RequestError } from '../ui'
import { useInvalidateCatalog } from './catalog-data'
import { providerKinds, providerSchema, providerUpdate } from './catalog-forms'
import type { Meta, Provider } from './catalog-forms'

export function Providers({
  providers,
  meta,
}: {
  providers: Array<Provider>
  meta: Meta
}) {
  useLocale()
  const [editing, setEditing] = useState<Provider | 'new' | null>(null)
  return (
    <section className="grid gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-lg font-semibold">{t`Providers`}</h3>
        <Button onClick={() => setEditing('new')}>{t`Add provider`}</Button>
      </div>
      {providers.length === 0 && (
        <p className="text-sm text-muted-foreground">{t`No providers yet.`}</p>
      )}
      {providers.map((provider) => (
        <ProviderRow
          key={provider.name}
          provider={provider}
          onEdit={() => setEditing(provider)}
        />
      ))}
      {editing && (
        <ProviderEditor
          provider={editing === 'new' ? undefined : editing}
          kinds={providerKinds.filter((kind) =>
            meta.provider_kinds.includes(kind),
          )}
          onClose={() => setEditing(null)}
        />
      )}
    </section>
  )
}

function ProviderRow({
  provider,
  onEdit,
}: {
  provider: Provider
  onEdit: () => void
}) {
  useLocale()
  const invalidate = useInvalidateCatalog()
  const toggle = $api.useMutation(
    'put',
    '/v1/operator/ai/catalog/providers/{name}',
    { onSuccess: invalidate },
  )
  const remove = $api.useMutation(
    'delete',
    '/v1/operator/ai/catalog/providers/{name}',
    { onSuccess: invalidate },
  )
  const name = provider.name
  const params = { path: { name } }
  return (
    <Card className="grid gap-2 p-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium break-all">{name}</span>
            <Badge variant="secondary">{provider.kind}</Badge>
            {!provider.enabled && (
              <Badge variant="outline">{t`Disabled`}</Badge>
            )}
          </div>
          <div className="mt-1 flex flex-wrap gap-x-3 break-all text-muted-foreground">
            <span>{provider.base_url ?? t`Default endpoint`}</span>
            <span>
              {provider.has_key ? provider.api_key_masked : t`No API key`}
            </span>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Switch
            nativeButton
            type="button"
            checked={provider.enabled}
            aria-label={t`Enable ${name}`}
            disabled={toggle.isPending || remove.isPending}
            onCheckedChange={(enabled) =>
              toggle.mutate({ params, body: { enabled } })
            }
          />
          <Button
            size="sm"
            variant="outline"
            onClick={onEdit}
            disabled={toggle.isPending || remove.isPending}
          >{t`Edit`}</Button>
          <ConfirmAction
            label={t`Delete`}
            title={t`Delete provider ${name}?`}
            description={t`Reassign or disable any active models using this provider before deleting it. An active model needs an enabled provider for the snapshot to load.`}
            disabled={toggle.isPending}
            action={() => remove.mutateAsync({ params })}
          />
        </div>
      </div>
      <RequestError error={toggle.error} />
    </Card>
  )
}

export function ProviderEditor({
  provider,
  kinds,
  onClose,
}: {
  provider?: Provider
  kinds: ReadonlyArray<Provider['kind']>
  onClose: () => void
}) {
  useLocale()
  const invalidate = useInvalidateCatalog()
  const create = $api.useMutation('post', '/v1/operator/ai/catalog/providers', {
    gcTime: 0,
    onSuccess: invalidate,
  })
  const update = $api.useMutation(
    'put',
    '/v1/operator/ai/catalog/providers/{name}',
    { gcTime: 0, onSuccess: invalidate },
  )
  const schema = providerSchema()
  const form = useForm({
    defaultValues: {
      name: provider?.name ?? '',
      kind: provider?.kind ?? kinds[0] ?? 'openai_compatible',
      base_url: provider?.base_url ?? '',
      api_key: '',
      enabled: provider?.enabled ?? true,
    },
    validators: { onSubmit: schema },
    onSubmit: async ({ value }) => {
      const draft = schema.parse(value)
      try {
        if (provider) {
          await update.mutateAsync({
            params: { path: { name: provider.name } },
            body: providerUpdate(draft),
          })
        } else {
          await create.mutateAsync({
            body: { ...draft, base_url: draft.base_url || null },
          })
        }
        onClose()
      } catch {
        // Mutation state keeps the request error visible with the draft.
      }
    },
  })
  const pending = create.isPending || update.isPending
  const name = provider?.name ?? ''
  const dirty = useStore(form.store, (state) => !state.isDefaultValue)
  return (
    <EditorDialog
      title={provider ? t`Edit provider ${name}` : t`Add provider`}
      onClose={onClose}
      dirty={dirty}
      pending={pending}
    >
      <form
        className="grid gap-3"
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void form.handleSubmit()
        }}
      >
        <fieldset className="grid gap-3" disabled={pending}>
          <form.Field name="name">
            {(field) => (
              <LabeledInput
                label={t`Provider name`}
                value={field.state.value}
                disabled={Boolean(provider)}
                onChange={(event) => field.handleChange(event.target.value)}
                errors={field.state.meta.errors}
              />
            )}
          </form.Field>
          <form.Field name="kind">
            {(field) => (
              <Choice
                label={t`Provider kind`}
                value={field.state.value}
                items={
                  kinds.includes(field.state.value)
                    ? kinds
                    : [field.state.value, ...kinds]
                }
                onChange={field.handleChange}
              />
            )}
          </form.Field>
          <form.Field name="base_url">
            {(field) => (
              <LabeledInput
                label={t`Base URL (optional)`}
                value={field.state.value}
                onChange={(event) => field.handleChange(event.target.value)}
                errors={field.state.meta.errors}
              />
            )}
          </form.Field>
          <form.Field name="api_key">
            {(field) => (
              <LabeledInput
                label={t`API key`}
                type="password"
                autoComplete="new-password"
                placeholder={
                  provider?.has_key ? provider.api_key_masked : undefined
                }
                value={field.state.value}
                onChange={(event) => field.handleChange(event.target.value)}
              />
            )}
          </form.Field>
          {provider?.has_key && (
            <p className="text-sm text-muted-foreground">{t`Leave the API key blank to keep the stored key.`}</p>
          )}
          <form.Field name="enabled">
            {(field) => (
              <label className="flex w-fit items-center gap-2 text-sm">
                <Switch
                  nativeButton
                  type="button"
                  checked={field.state.value}
                  onCheckedChange={field.handleChange}
                />
                {t`Enabled`}
              </label>
            )}
          </form.Field>
          <RequestError error={create.error ?? update.error} />
          <Button className="justify-self-end" type="submit">
            {pending ? t`Saving…` : t`Save provider`}
          </Button>
        </fieldset>
      </form>
    </EditorDialog>
  )
}
