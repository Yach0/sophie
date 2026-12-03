import { useForm, useStore } from '@tanstack/react-form'
import {
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import { useState } from 'react'
import { toast } from 'sonner'
import { t } from 'ttag'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { components } from '@/lib/api-schema'
import { api } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
import { ActionBuilder, actionPayload, toDraft } from '../action-fields'
import type { ActionOption } from '../action-fields'
import {
  filterActionCatalogOptions,
  isFiltersUnavailable,
  retryFilterQuery,
} from '../filter-action-catalog'
import {
  chatParams,
  DirtyGuard,
  FormError,
  LoadError,
  ModuleLoading,
  mutationError,
  panelClass,
  ReadOnlyBanner,
} from '../shared'
import type { ModuleProps } from '../shared'

type Filter = components['schemas']['FilterResponse']
type Payload = components['schemas']['FilterCreate']
type Editor = { kind: 'new' } | { kind: 'edit'; filterId: string }
const endpoint = '/v1/chats/{chat_iid}/filters'
const itemEndpoint = '/v1/chats/{chat_iid}/filters/{filter_id}'

function itemParams(chatIid: string, filterId: string) {
  return { params: { path: { chat_iid: chatIid, filter_id: filterId } } }
}

function filtersOptions(chatIid: string) {
  return queryOptions({
    queryKey: ['get', endpoint, chatIid],
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET(endpoint, {
        ...chatParams(chatIid),
        signal,
      })
      if (!data) throw new ApiError(response.status, error)
      return data.filters
    },
    retry: retryFilterQuery,
  })
}

function filterOptions(chatIid: string, filterId: string) {
  return queryOptions({
    queryKey: ['get', itemEndpoint, chatIid, filterId],
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET(itemEndpoint, {
        ...itemParams(chatIid, filterId),
        signal,
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
    retry: retryFilterQuery,
  })
}

export function Filters({ chatIid, canEdit }: ModuleProps) {
  useLocale()
  const [search, setSearch] = useState('')
  const [editor, setEditor] = useState<Editor | null>(null)
  const [remove, setRemove] = useState<Filter | null>(null)
  const client = useQueryClient()
  const options = filtersOptions(chatIid)
  const query = useQuery(options)
  const catalog = useQuery({
    ...filterActionCatalogOptions(),
    enabled: canEdit,
  })
  const deletion = useMutation({
    mutationFn: async (filter: Filter) => {
      const { error, response } = await api.DELETE(
        itemEndpoint,
        itemParams(chatIid, filter.id),
      )
      if (!response.ok) throw new ApiError(response.status, error)
    },
    onMutate: () => client.cancelQueries({ queryKey: options.queryKey }),
    onSuccess: (_result, filter) => {
      client.setQueryData(options.queryKey, (filters) =>
        filters?.filter(({ id }) => id !== filter.id),
      )
      client.removeQueries({
        queryKey: filterOptions(chatIid, filter.id).queryKey,
        exact: true,
      })
      setRemove(null)
      toast.success(t`Filter deleted.`)
    },
    onError: (error) => mutationError(error, t`Could not delete the filter.`),
  })
  const retry = () => {
    void query.refetch()
    if (canEdit) void catalog.refetch()
  }
  const filters = query.data
  const term = search.trim().toLocaleLowerCase()
  const matches =
    filters?.filter(({ handler }) =>
      handler.toLocaleLowerCase().includes(term),
    ) ?? []
  const actions = catalog.data?.actions.filter(({ as_filter }) => as_filter)
  const writesBlocked = query.isError || (canEdit && catalog.isError)
  const editing = canEdit ? editor : null
  const maxActions = catalog.data?.limits.max_actions_per_filter ?? 0

  return (
    <div className="grid gap-4">
      {!canEdit && <ReadOnlyBanner permission="canChangeInfo" />}
      {!filters ? (
        query.isPending ? (
          <ModuleLoading />
        ) : (
          <FiltersLoadError error={query.error} retry={retry} />
        )
      ) : (
        <>
          {writesBlocked && (
            <FiltersLoadError
              error={query.error ?? catalog.error}
              retry={retry}
            />
          )}
          {editing && actions ? (
            <FilterEditor
              key={editing.kind === 'edit' ? editing.filterId : 'new'}
              chatIid={chatIid}
              editor={editing}
              catalog={actions}
              maxActions={maxActions}
              saveDisabled={writesBlocked}
              close={() => setEditor(null)}
            />
          ) : (
            <div className={panelClass}>
              <div className="flex flex-wrap items-end gap-3">
                <label className="grid min-w-44 grow gap-2 text-sm font-medium">
                  {t`Search filters`}
                  <Input
                    type="search"
                    value={search}
                    disabled={!canEdit}
                    onChange={(event) => setSearch(event.target.value)}
                  />
                </label>
                <Button
                  type="button"
                  disabled={
                    !canEdit ||
                    writesBlocked ||
                    !actions?.length ||
                    deletion.isPending
                  }
                  onClick={() => setEditor({ kind: 'new' })}
                >{t`Create filter`}</Button>
              </div>
              {canEdit && catalog.isPending && (
                <p
                  role="status"
                  className="text-sm text-muted-foreground"
                >{t`Loading filter actions…`}</p>
              )}
              {canEdit && actions?.length === 0 && (
                <p className="text-sm text-muted-foreground">{t`No filter actions are available.`}</p>
              )}
              {!matches.length ? (
                <p className="text-sm text-muted-foreground">
                  {term
                    ? t`No filters match your search.`
                    : t`No filters have been created.`}
                </p>
              ) : (
                <ul className="divide-y rounded-lg border">
                  {matches.map((filter) => (
                    <li
                      key={filter.id}
                      className="flex flex-wrap items-center justify-between gap-3 p-3"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="font-medium break-words">
                          {filter.handler}
                        </p>
                        {filter.actions.length > 0 && (
                          <ul className="grid gap-1 text-sm text-muted-foreground">
                            {filter.actions.map((action) => (
                              <li key={action.name} className="break-words">
                                {action.title ?? action.name}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                      <div className="flex gap-2">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={
                            !canEdit ||
                            writesBlocked ||
                            !actions ||
                            deletion.isPending
                          }
                          onClick={() =>
                            setEditor({ kind: 'edit', filterId: filter.id })
                          }
                        >{t`Edit`}</Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="destructive"
                          disabled={
                            !canEdit || writesBlocked || deletion.isPending
                          }
                          onClick={() => setRemove(filter)}
                        >{t`Delete`}</Button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </>
      )}
      <ConfirmDialog
        open={Boolean(remove) && canEdit && !writesBlocked}
        onOpenChange={(open) => {
          if (!open) setRemove(null)
        }}
        title={t`Delete this filter?`}
        description={t`Its trigger and actions will be removed from this chat.`}
        confirmLabel={t`Delete filter`}
        pending={deletion.isPending}
        destructive
        onConfirm={() => {
          if (remove && canEdit && !writesBlocked && !deletion.isPending)
            deletion.mutate(remove)
        }}
      />
    </div>
  )
}

function FiltersLoadError({
  error,
  retry,
}: {
  error: unknown
  retry: () => void
}) {
  useLocale()
  if (!isFiltersUnavailable(error))
    return <LoadError error={error} retry={retry} />

  return (
    <div role="status" className={panelClass}>
      <p>{t`Filters are disabled or unavailable for this chat.`}</p>
      <Button
        className="w-fit"
        type="button"
        variant="outline"
        onClick={retry}
      >{t`Retry`}</Button>
    </div>
  )
}

interface EditorProps {
  chatIid: string
  catalog: Array<ActionOption>
  maxActions: number
  saveDisabled: boolean
  close: () => void
}

function FilterEditor({ editor, ...props }: EditorProps & { editor: Editor }) {
  return editor.kind === 'edit' ? (
    <ExistingFilterEditor {...props} filterId={editor.filterId} />
  ) : (
    <FilterForm {...props} />
  )
}

function ExistingFilterEditor({
  filterId,
  ...props
}: EditorProps & { filterId: string }) {
  useLocale()
  const query = useQuery(filterOptions(props.chatIid, filterId))
  if (query.data)
    return (
      <>
        {query.isError && (
          <FiltersLoadError
            error={query.error}
            retry={() => void query.refetch()}
          />
        )}
        <FilterForm
          {...props}
          filter={query.data}
          saveDisabled={props.saveDisabled || query.isError}
        />
      </>
    )
  return (
    <div className="grid gap-3">
      <Button
        className="w-fit"
        type="button"
        variant="outline"
        onClick={props.close}
      >{t`Back to filters`}</Button>
      {query.isPending ? (
        <ModuleLoading />
      ) : (
        <FiltersLoadError
          error={query.error}
          retry={() => void query.refetch()}
        />
      )}
    </div>
  )
}

function FilterForm({
  chatIid,
  catalog,
  maxActions,
  filter,
  close,
  saveDisabled,
}: EditorProps & { filter?: Filter }) {
  useLocale()
  const [discard, setDiscard] = useState(false)
  const client = useQueryClient()
  const options = filtersOptions(chatIid)
  const save = useMutation({
    mutationFn: async (body: Payload) => {
      const result = filter
        ? await api.PATCH(itemEndpoint, {
            ...itemParams(chatIid, filter.id),
            body,
          })
        : await api.POST(endpoint, { ...chatParams(chatIid), body })
      if (!result.data) throw new ApiError(result.response.status, result.error)
      return result.data
    },
    onMutate: () => client.cancelQueries({ queryKey: options.queryKey }),
    onSuccess: (saved) => {
      client.setQueryData(options.queryKey, (filters = []) =>
        filter
          ? filters.map((item) => (item.id === saved.id ? saved : item))
          : [...filters, saved],
      )
      client.setQueryData(filterOptions(chatIid, saved.id).queryKey, saved)
      toast.success(filter ? t`Filter saved.` : t`Filter created.`)
    },
    onError: (error) => mutationError(error, t`Could not save the filter.`),
  })
  const schema = z.object({
    handler: z.string().trim().min(1),
    actions: z
      .array(z.object({ name: z.string().min(1) }))
      .min(1)
      .max(maxActions),
  })
  const form = useForm({
    defaultValues: {
      handler: filter?.handler ?? '',
      actions: filter?.actions.map((action) => toDraft(action, catalog)) ?? [],
    },
    validators: {
      onSubmit: ({ value }) => {
        if (!schema.shape.handler.safeParse(value.handler).success)
          return t`Enter a trigger for the filter.`
        if (!schema.shape.actions.safeParse(value.actions).success)
          return t`Add at least one action and stay within the action limit.`
        if (
          new Set(value.actions.map(({ name }) => name)).size !==
          value.actions.length
        )
          return t`Choose a different type for each action.`
        try {
          value.actions.forEach((action) => actionPayload(action, catalog))
        } catch (error) {
          if (error instanceof Error) return error.message
          throw error
        }
      },
    },
    onSubmit: async ({ value }) => {
      if (saveDisabled) return
      try {
        await save.mutateAsync({
          handler: value.handler.trim(),
          actions: value.actions.map((action) =>
            actionPayload(action, catalog),
          ),
        })
        close()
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
      className={panelClass}
      onSubmit={(event) => {
        event.preventDefault()
        if (!saveDisabled) void form.handleSubmit()
      }}
      noValidate
    >
      <DirtyGuard dirty={dirty} />
      <h3 className="font-semibold">
        {filter ? t`Edit filter` : t`Create filter`}
      </h3>
      <form.Field name="handler">
        {(field) => (
          <label className="grid gap-2 text-sm font-medium">
            {t`Trigger keyword`}
            <Input
              value={field.state.value}
              disabled={busy}
              onChange={(event) => field.handleChange(event.target.value)}
            />
          </label>
        )}
      </form.Field>
      <form.Field name="actions">
        {(field) => (
          <ActionBuilder
            actions={field.state.value}
            catalog={catalog}
            maxActions={maxActions}
            disabled={busy}
            onChange={field.handleChange}
          />
        )}
      </form.Field>
      <form.Subscribe selector={(state) => state.errors}>
        {(errors) => <FormError errors={errors} />}
      </form.Subscribe>
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          disabled={saveDisabled || busy || (Boolean(filter) && !dirty)}
        >
          {filter ? t`Save filter` : t`Create filter`}
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={busy}
          onClick={() => {
            if (dirty) setDiscard(true)
            else close()
          }}
        >{t`Cancel`}</Button>
      </div>
      <ConfirmDialog
        open={discard}
        onOpenChange={setDiscard}
        title={t`Discard filter changes?`}
        description={t`Return to the list and discard your changes.`}
        confirmLabel={t`Discard changes`}
        onConfirm={close}
        destructive
      />
    </form>
  )
}
