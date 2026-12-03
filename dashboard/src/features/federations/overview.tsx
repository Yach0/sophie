import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { t } from 'ttag'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { chatsQueryOptions } from '@/features/chats/api'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import {
  chatObjectIdSchema,
  federationNameSchema,
  federationParams,
  federationsQuery,
  useInvalidateFederation,
} from './federation-data'
import { FederationConfirm, FederationTextEditor } from './federation-ui'
import type { Federation } from './federation-data'

export function Overview({
  federation,
  owner,
  onDeleted,
}: {
  federation: Federation
  owner: boolean
  onDeleted: () => Promise<unknown>
}) {
  useLocale()
  const [editor, setEditor] = useState<'rename' | 'log' | null>(null)
  const name = federation.fed_name
  const fedId = federation.fed_id
  const params = federationParams(fedId)
  const queryClient = useQueryClient()
  const chats = useQuery(chatsQueryOptions())
  const invalidate = useInvalidateFederation(fedId)
  const rename = $api.useMutation('patch', '/v1/federations/{fed_id}', {
    onSuccess: invalidate,
  })
  const setLog = $api.useMutation(
    'post',
    '/v1/federations/{fed_id}/log-channel',
    { onSuccess: invalidate },
  )
  const clearLog = $api.useMutation(
    'delete',
    '/v1/federations/{fed_id}/log-channel',
    { onSuccess: invalidate },
  )
  const remove = $api.useMutation('delete', '/v1/federations/{fed_id}', {
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: federationsQuery.queryKey }),
  })
  const log = chats.data?.find(
    (chat) => chat.chat_iid === federation.log_chat_iid,
  )
  const logId = federation.log_chat_iid
  return (
    <div className="grid gap-3">
      <Card className="gap-3 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-semibold">{t`Federation settings`}</h3>
          <Badge variant="outline">
            {owner ? t`Owner access` : t`Administrator access`}
          </Badge>
        </div>
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-muted-foreground">{t`Federation ID`}</dt>
            <dd className="break-all font-mono">{fedId}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">{t`Log channel`}</dt>
            <dd className="break-all">
              {log?.title ?? logId ?? t`No log channel set`}
            </dd>
          </div>
        </dl>
        {!owner && (
          <p className="text-sm text-muted-foreground">{t`The federation owner can change these settings.`}</p>
        )}
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="outline"
            disabled={!owner}
            onClick={() => setEditor('rename')}
          >{t`Rename`}</Button>
          {logId ? (
            <FederationConfirm
              label={t`Clear log channel`}
              title={t`Clear the federation log channel?`}
              description={t`Federation events will stop posting to the current log channel.`}
              disabled={!owner}
              action={() => clearLog.mutateAsync({ params })}
            />
          ) : (
            <Button
              size="sm"
              variant="outline"
              disabled={!owner}
              onClick={() => setEditor('log')}
            >{t`Set log channel`}</Button>
          )}
          <FederationConfirm
            label={t`Delete federation`}
            title={t`Delete ${name}?`}
            description={t`This permanently deletes the federation and its settings.`}
            disabled={!owner}
            action={async () => {
              await remove.mutateAsync({ params })
              await onDeleted()
            }}
          />
        </div>
      </Card>
      {owner && editor === 'rename' && (
        <FederationTextEditor
          title={t`Rename federation`}
          label={t`Federation name`}
          submitLabel={t`Save name`}
          initial={name}
          schema={federationNameSchema()}
          onSave={(value) =>
            rename.mutateAsync({ params, body: { name: value } })
          }
          onClose={() => setEditor(null)}
        />
      )}
      {owner && editor === 'log' && (
        <FederationTextEditor
          title={t`Set log channel`}
          label={t`Log channel SophieHub ID`}
          submitLabel={t`Set log channel`}
          schema={chatObjectIdSchema()}
          options={chats.data?.map((chat) => ({
            value: chat.chat_iid,
            label: chat.title,
          }))}
          description={t`Choose a chat from your list or enter its SophieHub ID.`}
          onSave={(chat_iid) =>
            setLog.mutateAsync({ params, body: { chat_iid } })
          }
          onClose={() => setEditor(null)}
        />
      )}
    </div>
  )
}
