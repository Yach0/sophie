import { useForm, useStore } from '@tanstack/react-form'
import {
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import type { Readable, Writable } from 'openapi-typescript-helpers'
import { useCallback, useMemo, useState } from 'react'
import { toast } from 'sonner'
import { t } from 'ttag'
import { z } from 'zod'
import { ChatBubble } from '@/components/chat-bubble'
import {
  apiButtonsToEditor,
  editorButtonsToApi,
  htmlToTelegram,
  TelegramEditorMediaProvider,
  TelegramMarkdownEditor,
  telegramToHtml,
} from '@/components/telegram-editor'
import type { TelegramMarkdownEditorProps } from '@/components/telegram-editor'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import type { components } from '@/lib/api-schema'
import { api } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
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

type RulesResponse = Readable<components['schemas']['RulesResponse']>
type RulesPayload = Writable<components['schemas']['RulesPayload']>

const endpoint = '/v1/chats/{chat_iid}/rules'

function rulesOptions(chatIid: string) {
  return queryOptions({
    queryKey: ['get', endpoint, chatIid],
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET(endpoint, {
        ...chatParams(chatIid),
        signal,
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
  })
}

function rulesValues(rules: RulesResponse) {
  return {
    content:
      rules.parse_mode === 'md'
        ? (rules.text ?? '')
        : telegramToHtml(rules.text ?? ''),
    buttons: apiButtonsToEditor(rules.buttons ?? []),
    preview: rules.preview ?? false,
  }
}

export function Rules({ chatIid, canEdit }: ModuleProps) {
  useLocale()
  const query = useQuery(rulesOptions(chatIid))
  return (
    <div className="grid gap-4">
      {!canEdit && <ReadOnlyBanner permission="canChangeInfo" />}
      {query.data ? (
        <RulesForm rules={query.data} chatIid={chatIid} canEdit={canEdit} />
      ) : query.isPending ? (
        <ModuleLoading />
      ) : (
        <LoadError error={query.error} retry={() => void query.refetch()} />
      )}
    </div>
  )
}

function RulesForm({
  rules,
  chatIid,
  canEdit,
}: ModuleProps & { rules: RulesResponse }) {
  useLocale()
  const [confirmClear, setConfirmClear] = useState(false)
  const queryClient = useQueryClient()
  const { queryKey } = rulesOptions(chatIid)
  const update = useMutation({
    mutationFn: async (body: RulesPayload) => {
      const { data, error, response } = await api.PUT(endpoint, {
        ...chatParams(chatIid),
        body,
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
    onMutate: () => queryClient.cancelQueries({ queryKey }),
    onError: (error) => mutationError(error, t`Could not update the rules.`),
  })
  const defaults = useMemo(() => rulesValues(rules), [rules])
  const schema = z.object({
    content: z.string(),
    buttons: z.array(z.object({ text: z.string().trim().min(1) })),
    preview: z.boolean(),
  })

  async function save(body: RulesPayload, clear = false) {
    try {
      const result = await update.mutateAsync(body)
      form.reset(rulesValues(result))
      queryClient.setQueryData(queryKey, result)
      setConfirmClear(false)
      toast.success(clear ? t`Rules cleared.` : t`Rules saved.`)
    } catch {
      // The mutation reports errors and the form retains the draft.
    }
  }

  const form = useForm({
    defaultValues: defaults,
    validators: {
      onSubmit: ({ value }) => {
        if (!schema.safeParse(value).success)
          return t`Enter a label for each message button.`
        if (
          !(rules.parse_mode === 'md'
            ? value.content.trim()
            : htmlToTelegram(value.content)) &&
          !value.buttons.length &&
          !rules.file &&
          !rules.files?.length &&
          !rules.rich_message
        ) {
          return t`Enter the rules or use Clear rules to remove them.`
        }
      },
    },
    onSubmit: async ({ value, formApi }) => {
      if (!canEdit) return
      await save({
        text: formApi.getFieldMeta('content')?.isDefaultValue
          ? rules.text
          : rules.parse_mode === 'md'
            ? value.content
            : htmlToTelegram(value.content),
        parse_mode: rules.parse_mode ?? 'html',
        buttons: formApi.getFieldMeta('buttons')?.isDefaultValue
          ? rules.buttons
          : editorButtonsToApi(value.buttons),
        preview: value.preview,
        ...(rules.files?.length
          ? { files: rules.files }
          : { file: rules.file ?? undefined }),
        rich_message: rules.rich_message,
      })
    },
  })
  const dirty = useStore(form.store, (state) => !state.isDefaultValue)
  const busy =
    useStore(form.store, (state) => state.isSubmitting) || update.isPending
  const disabled = !canEdit || busy
  const richBody = Boolean(rules.rich_message)
  const editorReadOnly = disabled || richBody
  const setEditorAccess = useCallback<
    NonNullable<TelegramMarkdownEditorProps['onReady']>
  >((editor) => editor.setEditable(!editorReadOnly, false), [editorReadOnly])
  const hasSavedRules = Boolean(
    rules.text ||
    rules.buttons?.length ||
    rules.file ||
    rules.files?.length ||
    rules.rich_message,
  )

  return (
    <form
      className={panelClass}
      onSubmit={(event) => {
        event.preventDefault()
        void form.handleSubmit()
      }}
      noValidate
    >
      <DirtyGuard dirty={canEdit && dirty} />
      <TelegramEditorMediaProvider>
        <form.Subscribe selector={(state) => state.values}>
          {({ content, buttons }) => {
            const markdown = rules.parse_mode === 'md'
            const previewText = markdown
              ? content
                  .replaceAll('&', '&amp;')
                  .replaceAll('<', '&lt;')
                  .replaceAll('>', '&gt;')
              : htmlToTelegram(content)
            const album = rules.files ?? []
            const captionMedia = album.at(-1) ?? rules.file
            return (
              <div className="grid gap-2">
                <h3 className="text-sm font-medium">{t`Message preview`}</h3>
                <div
                  className="rounded-lg border bg-muted/40 p-3"
                  inert={!canEdit}
                >
                  {album.slice(0, -1).map((file, index) => (
                    <ChatBubble
                      key={file.id + ':' + index}
                      mediaId={file.id}
                      contentType={file.type}
                    />
                  ))}
                  {previewText || buttons.length || captionMedia ? (
                    <ChatBubble
                      content={previewText}
                      buttons={buttons}
                      mediaId={captionMedia?.id}
                      contentType={captionMedia?.type}
                    />
                  ) : (
                    <p className="text-sm text-muted-foreground">{t`No rule message to preview.`}</p>
                  )}
                </div>
                {richBody && (
                  <p className="text-sm text-muted-foreground">{t`Edit the rich message body in Telegram. You can update link previews or clear the rules here.`}</p>
                )}
              </div>
            )
          }}
        </form.Subscribe>
        <form.Field name="content">
          {(content) => (
            <form.Field name="buttons">
              {(buttons) =>
                rules.parse_mode === 'md' ? (
                  <label className="grid gap-2 text-sm font-medium">
                    {t`Rules in Telegram Markdown`}
                    <Textarea
                      value={content.state.value}
                      disabled={editorReadOnly}
                      onChange={(event) =>
                        content.handleChange(event.target.value)
                      }
                    />
                  </label>
                ) : (
                  <div
                    role="group"
                    aria-label={t`Rules message`}
                    className="min-w-0"
                  >
                    <TelegramMarkdownEditor
                      value={content.state.value}
                      onChange={
                        editorReadOnly ? undefined : content.handleChange
                      }
                      onReady={setEditorAccess}
                      debounce={0}
                      placeholder={t`Write the chat rules…`}
                      readOnly={editorReadOnly}
                      buttons={buttons.state.value}
                      onButtonsChange={
                        editorReadOnly ? undefined : buttons.handleChange
                      }
                    />
                  </div>
                )
              }
            </form.Field>
          )}
        </form.Field>
      </TelegramEditorMediaProvider>
      <form.Field name="preview">
        {(field) => (
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={field.state.value}
              disabled={disabled}
              onChange={(event) => field.handleChange(event.target.checked)}
            />
            {t`Enable link previews`}
          </label>
        )}
      </form.Field>
      <form.Subscribe selector={(state) => state.errors}>
        {(errors) => <FormError errors={errors} />}
      </form.Subscribe>
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          disabled={disabled || !dirty}
        >{t`Save rules`}</Button>
        <Button
          type="button"
          variant="destructive"
          disabled={disabled || !hasSavedRules}
          onClick={() => setConfirmClear(true)}
        >{t`Clear rules`}</Button>
      </div>
      <ConfirmDialog
        open={confirmClear && canEdit}
        onOpenChange={setConfirmClear}
        title={t`Clear the chat rules?`}
        description={t`This removes the rule message, its attachments, and its buttons.`}
        confirmLabel={t`Clear rules`}
        pending={busy}
        destructive
        onConfirm={() => {
          if (!disabled) void save({}, true)
        }}
      />
    </form>
  )
}
