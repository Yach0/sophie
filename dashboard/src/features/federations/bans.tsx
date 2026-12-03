import { useForm, useStore } from '@tanstack/react-form'
import { useState } from 'react'
import { msgid, ngettext, t } from 'ttag'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { EditorDialog } from '@/shared/ui/editor-dialog'
import {
  banSchema,
  federationParams,
  useInvalidateFederation,
} from './federation-data'
import {
  FederationConfirm,
  FederationError,
  FederationInput,
} from './federation-ui'

export const banPageSize = 50

export function FederationBans({ fedId }: { fedId: string }) {
  const { locale } = useLocale()
  const [offset, setOffset] = useState(0)
  const [adding, setAdding] = useState(false)
  const path = { fed_id: fedId }
  const bans = $api.useQuery('get', '/v1/federations/{fed_id}/bans', {
    params: { path, query: { limit: banPageSize, offset } },
  })
  const invalidate = useInvalidateFederation(fedId)
  const remove = $api.useMutation(
    'delete',
    '/v1/federations/{fed_id}/bans/{user_id}',
    { onSuccess: invalidate },
  )
  const page = bans.data
  const firstItem = (page?.offset ?? 0) + 1
  const lastItem = (page?.offset ?? 0) + (page?.items.length ?? 0)
  const total = page?.total ?? 0

  return (
    <section className="grid gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-lg font-semibold">{t`Federation bans`}</h3>
        <Button onClick={() => setAdding(true)}>{t`Add ban`}</Button>
      </div>
      {bans.isPending && <p role="status">{t`Loading bans…`}</p>}
      <FederationError error={bans.error} />
      {page && total === 0 && (
        <p className="text-sm text-muted-foreground">{t`No federation bans.`}</p>
      )}
      {page?.items.map((ban) => {
        const user = ban.user_id
        const date = new Date(ban.time).toLocaleString(
          locale.replaceAll('_', '-'),
        )
        const count = ban.banned_chats.length
        const { by: author, origin_fed: origin } = ban
        return (
          <Card
            key={ban.ban_iid}
            className="flex-row flex-wrap items-center justify-between gap-3 p-3"
          >
            <div className="grid min-w-0 gap-1">
              <div className="flex flex-wrap items-center gap-2">
                <h4 className="font-medium">{t`User ${user}`}</h4>
                {origin && (
                  <Badge variant="outline">{t`From subscription ${origin}`}</Badge>
                )}
              </div>
              <p className="break-words">{ban.reason ?? t`No reason given`}</p>
              <p className="text-xs text-muted-foreground">{t`${date} · Added by ${author}`}</p>
              <p className="text-xs text-muted-foreground">
                {ngettext(
                  msgid`Banned in ${count} chat`,
                  `Banned in ${count} chats`,
                  count,
                )}
              </p>
            </div>
            <FederationConfirm
              label={t`Unban`}
              title={t`Unban user ${user}?`}
              description={t`This removes the federation ban for this user.`}
              disabled={remove.isPending}
              action={async () => {
                await remove.mutateAsync({
                  params: { path: { ...path, user_id: user } },
                })
                if (
                  page.items.length === 1 &&
                  !page.has_more &&
                  page.offset > 0
                ) {
                  setOffset(Math.max(0, page.offset - page.limit))
                }
              }}
            />
          </Card>
        )
      })}
      {page && page.total > 0 && (
        <nav
          className="flex flex-wrap items-center justify-between gap-2 text-sm"
          aria-label={t`Ban pages`}
        >
          <p role="status" className="text-muted-foreground">
            {page.items.length
              ? t`Showing ${firstItem}–${lastItem} of ${total} bans`
              : t`No bans on this page.`}
          </p>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={page.offset === 0}
              onClick={() => setOffset(Math.max(0, page.offset - page.limit))}
            >{t`Previous`}</Button>
            <Button
              size="sm"
              variant="outline"
              disabled={!page.has_more}
              onClick={() => setOffset(page.offset + page.limit)}
            >{t`Next`}</Button>
          </div>
        </nav>
      )}
      {adding && <AddBan fedId={fedId} onClose={() => setAdding(false)} />}
    </section>
  )
}

function AddBan({ fedId, onClose }: { fedId: string; onClose: () => void }) {
  useLocale()
  const invalidate = useInvalidateFederation(fedId)
  const add = $api.useMutation('post', '/v1/federations/{fed_id}/bans', {
    onSuccess: invalidate,
  })
  const schema = banSchema()
  const form = useForm({
    defaultValues: { user_id: '', reason: '' },
    validators: { onSubmit: schema },
    onSubmit: async ({ value }) => {
      try {
        await add.mutateAsync({
          params: federationParams(fedId),
          body: schema.parse(value),
        })
        onClose()
      } catch {
        // Mutation state keeps the request error visible with the draft.
      }
    },
  })
  const dirty = useStore(form.store, (state) => !state.isDefaultValue)
  return (
    <EditorDialog
      className="max-w-lg"
      dirty={dirty}
      title={t`Add federation ban`}
      pending={add.isPending}
      onClose={onClose}
    >
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void form.handleSubmit()
        }}
      >
        <fieldset className="grid gap-3" disabled={add.isPending}>
          <form.Field name="user_id">
            {(field) => (
              <FederationInput
                label={t`Telegram user ID`}
                inputMode="numeric"
                value={field.state.value}
                onChange={(event) => field.handleChange(event.target.value)}
                errors={field.state.meta.errors}
              />
            )}
          </form.Field>
          <form.Field name="reason">
            {(field) => (
              <FederationInput
                label={t`Reason (optional)`}
                value={field.state.value}
                onChange={(event) => field.handleChange(event.target.value)}
              />
            )}
          </form.Field>
          <FederationError error={add.error} />
          <Button type="submit" className="justify-self-end">
            {add.isPending ? t`Adding ban…` : t`Add ban`}
          </Button>
        </fieldset>
      </form>
    </EditorDialog>
  )
}
