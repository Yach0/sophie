import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { t } from 'ttag'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { chatsQueryOptions } from '@/features/chats/api'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import {
  chatObjectIdSchema,
  federationParams,
  useInvalidateFederation,
} from './federation-data'
import {
  FederationConfirm,
  FederationError,
  FederationTextEditor,
} from './federation-ui'
import type { Federation } from './federation-data'

export function FederationChats({
  federation,
  owner,
  operator,
}: {
  federation: Federation
  owner: boolean
  operator: boolean
}) {
  useLocale()
  const [adding, setAdding] = useState(false)
  const fedId = federation.fed_id
  const params = federationParams(fedId)
  const chats = $api.useQuery('get', '/v1/federations/{fed_id}/chats', {
    params,
  })
  const myChats = useQuery({ ...chatsQueryOptions(), enabled: owner })
  const invalidate = useInvalidateFederation(fedId)
  const attach = $api.useMutation('post', '/v1/federations/{fed_id}/chats', {
    onSuccess: invalidate,
  })
  const detach = $api.useMutation(
    'delete',
    '/v1/federations/{fed_id}/chats/{chat_iid}',
    { onSuccess: invalidate },
  )
  const available = myChats.data?.filter(
    (chat) =>
      (operator || chat.permissions.status === 'creator') &&
      !federation.chat_iids.includes(chat.chat_iid),
  )
  const schema = chatObjectIdSchema().refine(
    (chatId) => !federation.chat_iids.includes(chatId),
    t`This chat already belongs to the federation.`,
  )

  return (
    <section className="grid gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-lg font-semibold">{t`Connected chats`}</h3>
        <Button
          disabled={!owner}
          onClick={() => setAdding(true)}
        >{t`Attach chat`}</Button>
      </div>
      {chats.isPending && <p role="status">{t`Loading connected chats…`}</p>}
      <FederationError error={chats.error} />
      {chats.data?.length === 0 && (
        <p className="text-sm text-muted-foreground">{t`No chats are connected.`}</p>
      )}
      {chats.data?.map((chat) => {
        const title = chat.title
        return (
          <Card
            key={chat.chat_iid}
            className="flex-row flex-wrap items-center justify-between gap-2 p-3"
          >
            <div className="min-w-0">
              <h4 className="break-all font-medium">{title}</h4>
              <code className="break-all text-xs text-muted-foreground">
                {chat.username ? '@' + chat.username : chat.chat_iid}
              </code>
            </div>
            <FederationConfirm
              label={t`Detach chat`}
              title={t`Detach ${title}?`}
              description={t`The chat will leave this federation.`}
              disabled={!owner || detach.isPending}
              action={() =>
                detach.mutateAsync({
                  params: { path: { fed_id: fedId, chat_iid: chat.chat_iid } },
                })
              }
            />
          </Card>
        )
      })}
      {owner && adding && (
        <FederationTextEditor
          title={t`Attach chat`}
          label={t`Chat SophieHub ID`}
          submitLabel={t`Attach chat`}
          description={t`Choose a chat you own or enter its SophieHub ID.`}
          schema={schema}
          options={available?.map((chat) => ({
            value: chat.chat_iid,
            label: chat.title,
          }))}
          onSave={(chat_iid) =>
            attach.mutateAsync({ params, body: { chat_iid } })
          }
          onClose={() => setAdding(false)}
        />
      )}
    </section>
  )
}

export function FederationSubscriptions({
  federation,
  owner,
}: {
  federation: Federation
  owner: boolean
}) {
  useLocale()
  const [adding, setAdding] = useState(false)
  const fedId = federation.fed_id
  const params = federationParams(fedId)
  const subscriptions = $api.useQuery(
    'get',
    '/v1/federations/{fed_id}/subscriptions',
    { params },
  )
  const invalidate = useInvalidateFederation(fedId)
  const add = $api.useMutation(
    'post',
    '/v1/federations/{fed_id}/subscriptions',
    { onSuccess: invalidate },
  )
  const remove = $api.useMutation(
    'delete',
    '/v1/federations/{fed_id}/subscriptions/{target_fed_id}',
    { onSuccess: invalidate },
  )
  const schema = z
    .string()
    .trim()
    .min(1, t`Enter a federation ID.`)
    .refine(
      (value) => value !== fedId,
      t`A federation cannot subscribe to itself.`,
    )
    .refine(
      (value) => !federation.subscribed_fed_ids.includes(value),
      t`This federation is already subscribed.`,
    )

  return (
    <section className="grid gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-lg font-semibold">{t`Subscriptions`}</h3>
        <Button
          disabled={!owner}
          onClick={() => setAdding(true)}
        >{t`Subscribe`}</Button>
      </div>
      {subscriptions.isPending && (
        <p role="status">{t`Loading subscriptions…`}</p>
      )}
      <FederationError error={subscriptions.error} />
      {subscriptions.data?.length === 0 && (
        <p className="text-sm text-muted-foreground">{t`No federation subscriptions.`}</p>
      )}
      {subscriptions.data?.map((subscription) => {
        const name = subscription.fed_name
        return (
          <Card
            key={subscription.fed_id}
            className="flex-row flex-wrap items-center justify-between gap-2 p-3"
          >
            <div className="min-w-0">
              <h4 className="break-all font-medium">{name}</h4>
              <code className="break-all text-xs text-muted-foreground">
                {subscription.fed_id}
              </code>
            </div>
            <FederationConfirm
              label={t`Unsubscribe`}
              title={t`Unsubscribe from ${name}?`}
              description={t`This removes the subscription from your federation.`}
              disabled={!owner || remove.isPending}
              action={() =>
                remove.mutateAsync({
                  params: {
                    path: { fed_id: fedId, target_fed_id: subscription.fed_id },
                  },
                })
              }
            />
          </Card>
        )
      })}
      {owner && adding && (
        <FederationTextEditor
          title={t`Subscribe to a federation`}
          label={t`Target federation ID`}
          submitLabel={t`Subscribe`}
          schema={schema}
          onSave={(target_fed_id) =>
            add.mutateAsync({ params, body: { target_fed_id } })
          }
          onClose={() => setAdding(false)}
        />
      )}
    </section>
  )
}
