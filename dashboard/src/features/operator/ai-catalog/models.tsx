import { useForm, useStore } from '@tanstack/react-form'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { t } from 'ttag'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { FieldError } from '@/components/ui/field'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { EditorDialog } from '@/shared/ui/editor-dialog'
import { Choice, ConfirmAction, LabeledInput, RequestError } from '../ui'
import { useInvalidateCatalog } from './catalog-data'
import { modelSchema, roleKey } from './catalog-forms'
import { detectContext, modelContext } from './context-window'
import { ModelPicker } from './model-picker'
import { RoleEditor } from './roles'
import type { Meta, Model, Provider, UpstreamModel } from './catalog-forms'

export function Models({
  models,
  providers,
  meta,
}: {
  models: Array<Model>
  providers: Array<Provider>
  meta: Meta
}) {
  const { locale } = useLocale()
  const [editing, setEditing] = useState<Model | 'new' | null>(null)
  const invalidate = useInvalidateCatalog()
  const remove = $api.useMutation(
    'delete',
    '/v1/operator/ai/catalog/models/{name}',
    { onSuccess: invalidate },
  )
  return (
    <section className="grid gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-lg font-semibold">{t`Models`}</h3>
        <Button
          onClick={() => setEditing('new')}
          disabled={!providers.length}
        >{t`Add model`}</Button>
      </div>
      {models.length === 0 && (
        <p className="text-sm text-muted-foreground">{t`No models yet.`}</p>
      )}
      {models.map((model) => {
        const provider = providers.find((item) => item.name === model.provider)
        const name = model.name
        const context = model.context_window_tokens?.toLocaleString(
          locale.replaceAll('_', '-'),
        )
        return (
          <Card
            key={name}
            className="flex-row flex-wrap items-center justify-between gap-3 p-3"
          >
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <code className="break-all font-medium">{name}</code>
                {!model.enabled && (
                  <Badge variant="outline">{t`Disabled`}</Badge>
                )}
              </div>
              <div className="flex flex-wrap gap-1">
                <Badge variant="secondary">{model.provider}</Badge>
                {model.enabled && !provider?.enabled && (
                  <Badge variant="destructive">{t`Provider unavailable`}</Badge>
                )}
                {!model.supports_images && (
                  <Badge variant="outline">{t`Text only`}</Badge>
                )}
                <Badge variant={context ? 'outline' : 'destructive'}>
                  {context ? t`${context} tokens` : t`Context unset`}
                </Badge>
                {model.roles.map((role) => (
                  <Badge key={roleKey(role)} variant="outline">
                    {roleKey(role)}
                    {role.priority ? ' #' + role.priority : ''}
                  </Badge>
                ))}
                {model.roles.length === 0 && (
                  <span className="text-muted-foreground">{t`No roles`}</span>
                )}
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setEditing(model)}
              >{t`Edit`}</Button>
              <ConfirmAction
                label={t`Delete`}
                title={t`Delete model ${name}?`}
                description={t`This also removes its role assignments.`}
                disabled={remove.isPending}
                action={() =>
                  remove.mutateAsync({ params: { path: { name } } })
                }
              />
            </div>
          </Card>
        )
      })}
      {editing && (
        <ModelEditor
          model={editing === 'new' ? undefined : editing}
          providers={providers}
          meta={meta}
          onClose={() => setEditing(null)}
        />
      )}
    </section>
  )
}

export function ModelEditor({
  model,
  providers,
  meta,
  onClose,
}: {
  model?: Model
  providers: Array<Provider>
  meta: Meta
  onClose: () => void
}) {
  const { locale } = useLocale()
  const [picking, setPicking] = useState(false)
  const [detection, setDetection] = useState<string>()
  const queryClient = useQueryClient()
  const invalidate = useInvalidateCatalog()
  const create = $api.useMutation('post', '/v1/operator/ai/catalog/models', {
    onSuccess: invalidate,
  })
  const update = $api.useMutation(
    'put',
    '/v1/operator/ai/catalog/models/{name}',
    { onSuccess: invalidate },
  )
  const schema = modelSchema()
  const form = useForm({
    defaultValues: {
      name: model?.name ?? '',
      provider: model?.provider ?? providers[0]?.name ?? '',
      api_name: model?.api_name ?? '',
      context_window_tokens: model?.context_window_tokens?.toString() ?? '',
      supports_reasoning: model?.supports_reasoning ?? true,
      supports_images: model?.supports_images ?? true,
      enabled: model?.enabled ?? true,
      roles: model?.roles ?? [],
    },
    validators: { onSubmit: schema },
    onSubmit: async ({ value }) => {
      const draft = schema.parse(value)
      const { name, ...fields } = draft
      const body = {
        ...fields,
        api_name: draft.api_name || null,
        context_window_tokens: draft.context_window_tokens
          ? Number(draft.context_window_tokens)
          : null,
      }
      try {
        if (model)
          await update.mutateAsync({
            params: { path: { name: model.name } },
            body,
          })
        else await create.mutateAsync({ body: { ...body, name } })
        onClose()
      } catch {
        // Mutation state keeps the request error visible with the draft.
      }
    },
  })
  const detect = useMutation({
    mutationFn: ({
      provider,
      modelId,
    }: {
      provider: string
      modelId: string
      previousContext: string
    }) => detectContext(queryClient, provider, modelId),
    onMutate: () => setDetection(undefined),
    onSuccess: (result, requested) => {
      const value = form.state.values
      if (
        value.provider !== requested.provider ||
        value.context_window_tokens !== requested.previousContext ||
        (value.api_name.trim() || value.name.trim()) !== requested.modelId
      )
        return
      if (!result) {
        setDetection(t`No context window found. You can enter it manually.`)
        return
      }
      form.setFieldValue('context_window_tokens', String(result.tokens))
      const tokens = result.tokens.toLocaleString(locale.replaceAll('_', '-'))
      const { source, id } = result
      setDetection(t`Detected ${tokens} tokens from ${source} for ${id}.`)
    },
  })

  function selectModel(picked: UpstreamModel) {
    const { provider } = form.state.values
    const custom =
      providers.find((item) => item.name === provider)?.kind !== 'openrouter'
    const name =
      model?.name ?? (custom ? provider + '/' + picked.id : picked.id)
    const upstream = name === picked.id ? '' : picked.id
    if (!model) form.setFieldValue('name', name)
    form.setFieldValue('api_name', upstream)
    if (picked.modalities?.length) {
      form.setFieldValue('supports_images', picked.modalities.includes('image'))
      if (picked.modalities.includes('reasoning'))
        form.setFieldValue('supports_reasoning', true)
    }
    const tokens = modelContext(picked)
    form.setFieldValue('context_window_tokens', tokens ? String(tokens) : '')
    setDetection(undefined)
    setPicking(false)
    if (!tokens)
      detect.mutate({ provider, modelId: picked.id, previousContext: '' })
  }

  const pending = create.isPending || update.isPending
  const name = model?.name ?? ''
  const dirty = useStore(form.store, (state) => !state.isDefaultValue)
  return (
    <EditorDialog
      title={model ? t`Edit model ${name}` : t`Add model`}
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
          <div className="grid gap-3 sm:grid-cols-2">
            <form.Field name="name">
              {(field) => (
                <LabeledInput
                  label={t`Model name`}
                  value={field.state.value}
                  disabled={Boolean(model)}
                  onChange={(event) => field.handleChange(event.target.value)}
                  errors={field.state.meta.errors}
                />
              )}
            </form.Field>
            <form.Field name="provider">
              {(field) => (
                <Choice
                  label={t`Provider`}
                  value={field.state.value}
                  items={[
                    ...new Set([
                      field.state.value,
                      ...providers.map((provider) => provider.name),
                    ]),
                  ]}
                  onChange={field.handleChange}
                />
              )}
            </form.Field>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <div className="min-w-48 flex-1">
              <form.Field name="api_name">
                {(field) => (
                  <LabeledInput
                    label={t`Upstream model ID (optional)`}
                    value={field.state.value}
                    onChange={(event) => field.handleChange(event.target.value)}
                  />
                )}
              </form.Field>
            </div>
            <form.Subscribe selector={(state) => state.values.provider}>
              {(provider) => (
                <>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={!provider || detect.isPending}
                    onClick={() => setPicking(true)}
                  >{t`Browse models`}</Button>
                  {picking && (
                    <ModelPicker
                      provider={provider}
                      onPick={selectModel}
                      onClose={() => setPicking(false)}
                    />
                  )}
                </>
              )}
            </form.Subscribe>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <div className="flex-1">
              <form.Field name="context_window_tokens">
                {(field) => (
                  <LabeledInput
                    label={t`Context window (tokens)`}
                    type="number"
                    min={1}
                    step={1}
                    value={field.state.value}
                    onChange={(event) => {
                      field.handleChange(event.target.value)
                      setDetection(undefined)
                    }}
                    errors={field.state.meta.errors}
                  />
                )}
              </form.Field>
            </div>
            <form.Subscribe selector={(state) => state.values}>
              {(value) => {
                const modelId = value.api_name.trim() || value.name.trim()
                return (
                  <Button
                    type="button"
                    variant="outline"
                    disabled={!modelId || !value.provider || detect.isPending}
                    onClick={() =>
                      detect.mutate({
                        provider: value.provider,
                        modelId,
                        previousContext: value.context_window_tokens,
                      })
                    }
                  >
                    {detect.isPending ? t`Detecting…` : t`Auto-detect`}
                  </Button>
                )
              }}
            </form.Subscribe>
          </div>
          {detection && (
            <p role="status" className="text-sm text-muted-foreground">
              {detection}
            </p>
          )}
          <div className="flex flex-wrap gap-4 text-sm">
            <form.Field name="supports_reasoning">
              {(field) => (
                <label className="flex items-center gap-2">
                  <Switch
                    nativeButton
                    type="button"
                    checked={field.state.value}
                    onCheckedChange={field.handleChange}
                  />
                  {t`Reasoning`}
                </label>
              )}
            </form.Field>
            <form.Field name="supports_images">
              {(field) => (
                <label className="flex items-center gap-2">
                  <Switch
                    nativeButton
                    type="button"
                    checked={field.state.value}
                    onCheckedChange={field.handleChange}
                  />
                  {t`Images`}
                </label>
              )}
            </form.Field>
            <form.Field name="enabled">
              {(field) => (
                <label className="flex items-center gap-2">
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
          </div>
          <form.Field name="roles">
            {(field) => (
              <>
                <RoleEditor
                  meta={meta}
                  roles={field.state.value}
                  onChange={field.handleChange}
                />
                <FieldError errors={field.state.meta.errors} />
              </>
            )}
          </form.Field>
          <RequestError error={create.error ?? update.error ?? detect.error} />
          <Button
            className="justify-self-end"
            type="submit"
            disabled={detect.isPending}
          >
            {pending ? t`Saving…` : t`Save model`}
          </Button>
        </fieldset>
      </form>
    </EditorDialog>
  )
}
