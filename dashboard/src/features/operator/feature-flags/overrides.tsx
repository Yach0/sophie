import { useForm, useStore } from '@tanstack/react-form'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { msgid, ngettext, t } from 'ttag'
import { z } from 'zod'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { EditorDialog } from '@/shared/ui/editor-dialog'
import { Choice, ConfirmAction, LabeledInput, RequestError } from '../ui'
import {
  chatIdSchema,
  chatOverridesPath,
  describeValue,
  featureRoles,
  flagValueSchema,
  roleOverridesQuery,
  useInvalidateFlags,
} from './flag-data'
import { FlagValueInput, InlineFlagValue } from './value-editor'
import type { ChatOverride, FeatureRole, Flag, FlagValue } from './flag-data'

export function ChatFilter({
  onLoad,
  allowAll = false,
}: {
  onLoad: (chat: number | undefined) => void
  allowAll?: boolean
}) {
  useLocale()
  const chatId = chatIdSchema()
  const form = useForm({
    defaultValues: { chat: '' },
    onSubmit: ({ value }) => onLoad(chatId.parse(value.chat)),
  })
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void form.handleSubmit()
      }}
    >
      <form.Field name="chat" validators={{ onSubmit: chatId }}>
        {(field) => (
          <LabeledInput
            label={t`Telegram chat ID`}
            value={field.state.value}
            errors={field.state.meta.errors}
            onChange={(event) => field.handleChange(event.target.value)}
          />
        )}
      </form.Field>
      <Button type="submit" variant="outline">{t`Load chat`}</Button>
      {allowAll && (
        <Button
          type="button"
          variant="ghost"
          onClick={() => {
            form.reset()
            onLoad(undefined)
          }}
        >{t`Show all chats`}</Button>
      )}
    </form>
  )
}

function OverrideEditor({
  flags,
  target,
  onSave,
  onClose,
  pending,
  error,
}: {
  flags: Array<Flag>
  target: { kind: 'chat'; chat?: number } | { kind: 'role' }
  onSave: (
    name: string,
    value: FlagValue,
    chat: number,
    role: FeatureRole,
  ) => Promise<unknown>
  onClose: () => void
  pending: boolean
  error: unknown
}) {
  useLocale()
  const selectedFlag = (feature: string) =>
    flags.find((flag) => flag.name === feature)
  const schema = z
    .object({
      feature: z
        .string()
        .refine((feature) => Boolean(selectedFlag(feature)), t`Select a flag.`),
      value: z.string(),
      chat: target.kind === 'chat' ? chatIdSchema() : z.string(),
      role: z.enum(featureRoles),
    })
    .superRefine((draft, context) => {
      const result = flagValueSchema(selectedFlag(draft.feature)).safeParse(
        draft.value,
      )
      if (!result.success) {
        for (const issue of result.error.issues) {
          context.addIssue({
            code: 'custom',
            path: ['value'],
            message: issue.message,
          })
        }
      }
    })
  const startingFlag = flags[0]
  const form = useForm({
    defaultValues: {
      feature: startingFlag?.name ?? '',
      value: String(startingFlag?.default ?? ''),
      chat:
        target.kind === 'chat' && target.chat !== undefined
          ? String(target.chat)
          : '',
      role: featureRoles[0] as FeatureRole,
    },
    validators: { onSubmit: schema },
    onSubmit: async ({ value }) => {
      const draft = schema.parse(value)
      const parsed = flagValueSchema(selectedFlag(draft.feature)).parse(
        draft.value,
      )
      try {
        await onSave(draft.feature, parsed, Number(draft.chat), draft.role)
        onClose()
      } catch {
        // Mutation state keeps the request error visible with the draft.
      }
    },
  })
  const dirty = useStore(form.store, (state) => !state.isDefaultValue)
  return (
    <EditorDialog
      title={
        target.kind === 'chat' ? t`Set chat override` : t`Set role override`
      }
      onClose={onClose}
      dirty={dirty}
      pending={pending}
    >
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void form.handleSubmit()
        }}
      >
        <fieldset className="grid gap-3" disabled={pending}>
          {target.kind === 'chat' ? (
            <form.Field name="chat">
              {(field) => (
                <LabeledInput
                  label={t`Telegram chat ID`}
                  value={field.state.value}
                  onChange={(event) => field.handleChange(event.target.value)}
                  errors={field.state.meta.errors}
                />
              )}
            </form.Field>
          ) : (
            <form.Field name="role">
              {(field) => (
                <Choice
                  label={t`Role`}
                  value={field.state.value}
                  items={featureRoles}
                  onChange={field.handleChange}
                />
              )}
            </form.Field>
          )}
          <form.Field name="feature">
            {(field) => (
              <Choice
                label={t`Feature flag`}
                value={field.state.value}
                items={flags.map((flag) => flag.name)}
                onChange={(name) => {
                  field.handleChange(name)
                  form.setFieldValue(
                    'value',
                    String(selectedFlag(name)?.default ?? ''),
                  )
                }}
              />
            )}
          </form.Field>
          <form.Subscribe selector={(state) => state.values.feature}>
            {(feature) => {
              const flag = selectedFlag(feature)
              return (
                flag && (
                  <form.Field name="value">
                    {(field) => (
                      <FlagValueInput
                        flag={flag}
                        label={t`Override value`}
                        value={field.state.value}
                        onChange={field.handleChange}
                        errors={field.state.meta.errors}
                      />
                    )}
                  </form.Field>
                )
              )
            }}
          </form.Subscribe>
          <RequestError error={error} />
          <Button
            type="submit"
            className="justify-self-end"
          >{t`Save override`}</Button>
        </fieldset>
      </form>
    </EditorDialog>
  )
}

export function useChatOverrideMutations() {
  const invalidate = useInvalidateFlags()
  const set = $api.useMutation(
    'put',
    '/v1/operator/feature-flags/{feature}/chat/{chat_tid}',
    { onSuccess: invalidate },
  )
  const remove = $api.useMutation(
    'delete',
    '/v1/operator/feature-flags/{feature}/chat/{chat_tid}',
    { onSuccess: invalidate },
  )
  return { set, remove }
}

function ChatOverrideRow({
  override,
  flag,
}: {
  override: ChatOverride
  flag?: Flag
}) {
  useLocale()
  const { set, remove } = useChatOverrideMutations()
  const { feature, chat_tid, value, source } = override
  const params = { path: { feature, chat_tid } }
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <code className="break-all">{feature}</code>
        {source === 'rollout' && <Badge variant="outline">{t`Rollout`}</Badge>}
      </div>
      <div className="flex flex-wrap items-end gap-2">
        {flag ? (
          <InlineFlagValue
            key={String(value)}
            flag={flag}
            value={value}
            pending={set.isPending || remove.isPending}
            error={set.error}
            onSave={(next) =>
              set.mutateAsync({ params, body: { value: next } })
            }
          />
        ) : (
          <span>{describeValue(value)}</span>
        )}
        <ConfirmAction
          label={t`Delete`}
          title={t`Delete ${feature} override for chat ${chat_tid}?`}
          description={t`The chat will use the normal flag resolution again.`}
          disabled={set.isPending}
          action={() => remove.mutateAsync({ params })}
        />
      </div>
    </div>
  )
}

export function ChatOverrides({ flags }: { flags: Array<Flag> }) {
  useLocale()
  const [chat, setChat] = useState<number>()
  const [adding, setAdding] = useState(false)
  const { set } = useChatOverrideMutations()
  const overrides = $api.useQuery('get', chatOverridesPath, {
    params: { query: { chat_tid: chat } },
  })
  const groups = new Map<number, Array<ChatOverride>>()
  for (const override of overrides.data ?? []) {
    const group = groups.get(override.chat_tid)
    if (group) group.push(override)
    else groups.set(override.chat_tid, [override])
  }

  return (
    <section className="grid gap-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <ChatFilter onLoad={setChat} allowAll />
        <Button
          disabled={!flags.length}
          onClick={() => {
            set.reset()
            setAdding(true)
          }}
        >{t`Add chat override`}</Button>
      </div>
      {overrides.isPending && <p role="status">{t`Loading chat overrides…`}</p>}
      <RequestError error={overrides.error} />
      {overrides.data?.length === 0 && (
        <p className="text-sm text-muted-foreground">{t`No chat overrides found.`}</p>
      )}
      {[...groups]
        .sort(([first], [second]) => first - second)
        .map(([chatId, items]) => {
          const count = items.length
          return (
            <Card key={chatId} className="divide-y gap-0 py-0">
              <div className="flex flex-wrap items-center gap-2 px-3 py-2">
                <h3 className="font-semibold">
                  {items[0]?.chat_title ?? t`Chat`}
                </h3>
                <code>{chatId}</code>
                <Badge variant="secondary">
                  {ngettext(
                    msgid`${count} override`,
                    `${count} overrides`,
                    count,
                  )}
                </Badge>
              </div>
              {items.map((item) => (
                <ChatOverrideRow
                  key={item.feature}
                  override={item}
                  flag={flags.find((flag) => flag.name === item.feature)}
                />
              ))}
            </Card>
          )
        })}
      {adding && (
        <OverrideEditor
          flags={flags}
          target={{ kind: 'chat', chat }}
          onClose={() => setAdding(false)}
          pending={set.isPending}
          error={set.error}
          onSave={(feature, value, chat_tid) =>
            set.mutateAsync({
              params: { path: { feature, chat_tid } },
              body: { value },
            })
          }
        />
      )}
    </section>
  )
}

function RoleOverrideRow({
  feature,
  role,
  value,
  flag,
}: {
  feature: string
  role: FeatureRole
  value: FlagValue
  flag?: Flag
}) {
  useLocale()
  const invalidate = useInvalidateFlags()
  const set = $api.useMutation(
    'put',
    '/v1/operator/feature-flags/{feature}/role/{role}',
    { onSuccess: invalidate },
  )
  const remove = $api.useMutation(
    'delete',
    '/v1/operator/feature-flags/{feature}/role/{role}',
    { onSuccess: invalidate },
  )
  const params = { path: { feature, role } }

  return (
    <Card className="flex-row flex-wrap items-center justify-between gap-3 p-3">
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <code className="break-all">{feature}</code>
        <Badge variant="secondary">{role}</Badge>
      </div>
      <div className="flex flex-wrap items-end gap-2">
        {flag ? (
          <InlineFlagValue
            key={String(value)}
            flag={flag}
            value={value}
            onSave={(next) =>
              set.mutateAsync({ params, body: { value: next } })
            }
            pending={set.isPending || remove.isPending}
            error={set.error}
          />
        ) : (
          <span>{describeValue(value)}</span>
        )}
        <ConfirmAction
          label={t`Delete`}
          title={t`Delete ${feature} override for role ${role}?`}
          description={t`Chats with this role will use the normal flag resolution again.`}
          disabled={set.isPending}
          action={() => remove.mutateAsync({ params })}
        />
      </div>
    </Card>
  )
}

export function RoleOverrides({ flags }: { flags: Array<Flag> }) {
  useLocale()
  const [adding, setAdding] = useState(false)
  const overrides = useQuery(roleOverridesQuery)
  const invalidate = useInvalidateFlags()
  const set = $api.useMutation(
    'put',
    '/v1/operator/feature-flags/{feature}/role/{role}',
    { onSuccess: invalidate },
  )
  return (
    <section className="grid gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-semibold">{t`Role overrides`}</h3>
        <Button
          disabled={!flags.length}
          onClick={() => {
            set.reset()
            setAdding(true)
          }}
        >{t`Add role override`}</Button>
      </div>
      {overrides.isPending && <p role="status">{t`Loading role overrides…`}</p>}
      <RequestError error={overrides.error} />
      {overrides.data?.length === 0 && (
        <p className="text-sm text-muted-foreground">{t`No role overrides found.`}</p>
      )}
      {overrides.data?.map((item) => (
        <RoleOverrideRow
          key={item.role + ':' + item.feature}
          {...item}
          flag={flags.find((flag) => flag.name === item.feature)}
        />
      ))}
      {adding && (
        <OverrideEditor
          flags={flags}
          target={{ kind: 'role' }}
          pending={set.isPending}
          error={set.error}
          onClose={() => setAdding(false)}
          onSave={(feature, value, _, role) =>
            set.mutateAsync({
              params: { path: { feature, role } },
              body: { value },
            })
          }
        />
      )}
    </section>
  )
}
