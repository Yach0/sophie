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
import { api } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
import { LoadError, ModuleLoading, mutationError, panelClass } from '../shared'

function warnOptions(chatIid: string, userTid: number | null) {
  return queryOptions({
    queryKey: ['warns-by-user', chatIid, userTid],
    enabled: userTid !== null,
    queryFn: async ({ signal }) => {
      if (userTid === null) return []
      const { data, error, response } = await api.GET(
        '/v1/chats/{chat_iid}/users/{user_tid}/warns',
        {
          params: { path: { chat_iid: chatIid, user_tid: userTid } },
          signal,
        },
      )
      if (!data) throw new ApiError(response.status, error)
      return data
    },
    retry: (count, error) =>
      !(error instanceof ApiError && error.status < 500) && count < 2,
  })
}

export function UserWarns({ chatIid }: { chatIid: string }) {
  const { locale } = useLocale()
  const [input, setInput] = useState('')
  const [invalid, setInvalid] = useState(false)
  const [userTid, setUserTid] = useState<number | null>(null)
  const [remove, setRemove] = useState<string | null>(null)
  const client = useQueryClient()
  const options = warnOptions(chatIid, userTid)
  const query = useQuery(options)
  const deletion = useMutation({
    mutationFn: async ({ id }: { id: string; tid: number }) => {
      const { error, response } = await api.DELETE(
        '/v1/chats/{chat_iid}/warns/{warn_iid}',
        {
          params: { path: { chat_iid: chatIid, warn_iid: id } },
        },
      )
      if (!response.ok) throw new ApiError(response.status, error)
    },
    onMutate: ({ tid }) =>
      client.cancelQueries({ queryKey: warnOptions(chatIid, tid).queryKey }),
    onError: (error) => mutationError(error, t`Could not delete the warning.`),
    onSuccess: (_result, { id, tid }) => {
      client.setQueryData(warnOptions(chatIid, tid).queryKey, (warns) =>
        warns?.filter((warn) => warn.id !== id),
      )
      setRemove(null)
      toast.success(t`Warning deleted.`)
    },
  })
  const formatter = new Intl.DateTimeFormat(locale.replaceAll('_', '-'), {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
  const warnings = query.data

  return (
    <section className={panelClass}>
      <h3 className="font-semibold">{t`User warnings`}</h3>
      <form
        className="flex flex-wrap items-end gap-3"
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          if (deletion.isPending) return
          const value = input.trim()
          const result = z
            .string()
            .regex(/^\d+$/)
            .transform(Number)
            .pipe(z.int().positive())
            .safeParse(value)
          setInvalid(!result.success)
          if (!result.success) return
          if (result.data === userTid) void query.refetch()
          else setUserTid(result.data)
        }}
      >
        <label className="grid min-w-44 grow gap-2 text-sm font-medium">
          {t`Telegram user ID`}
          <Input
            inputMode="numeric"
            value={input}
            disabled={deletion.isPending}
            aria-invalid={invalid}
            onChange={(event) => {
              setInput(event.target.value)
              setInvalid(false)
            }}
          />
        </label>
        <Button
          type="submit"
          disabled={deletion.isPending || query.isFetching}
        >{t`Look up warnings`}</Button>
      </form>
      {invalid && (
        <p
          role="alert"
          className="text-sm text-destructive"
        >{t`Enter a valid numeric Telegram user ID.`}</p>
      )}
      {userTid !== null && (
        <div className="grid gap-2">
          <h4 className="text-sm font-medium">{t`Active warnings for user ${userTid}`}</h4>
          {query.isError ? (
            <LoadError error={query.error} retry={() => void query.refetch()} />
          ) : !warnings ? (
            <ModuleLoading />
          ) : !warnings.length ? (
            <p className="text-sm text-muted-foreground">{t`This user has no active warnings.`}</p>
          ) : (
            <ul className="divide-y rounded-lg border">
              {warnings.map((warn) => {
                const date = warn.date ? new Date(warn.date) : null
                const validDate = date && Number.isFinite(date.getTime())
                return (
                  <li
                    key={warn.id}
                    className="flex flex-wrap items-center justify-between gap-3 p-3"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="break-words text-sm">
                        {warn.reason || t`No reason given.`}
                      </p>
                      <p className="text-sm text-muted-foreground">
                        {validDate ? (
                          <time dateTime={date.toISOString()}>
                            {formatter.format(date)}
                          </time>
                        ) : (
                          t`Date unavailable`
                        )}
                      </p>
                    </div>
                    <Button
                      type="button"
                      size="sm"
                      variant="destructive"
                      disabled={deletion.isPending}
                      onClick={() => setRemove(warn.id)}
                    >{t`Delete`}</Button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
      <ConfirmDialog
        open={remove !== null}
        onOpenChange={(open) => {
          if (!open) setRemove(null)
        }}
        title={t`Delete this warning?`}
        description={t`This removes the warning from the user’s record in this chat.`}
        confirmLabel={t`Delete warning`}
        pending={deletion.isPending}
        destructive
        onConfirm={() => {
          if (remove && userTid !== null && !deletion.isPending)
            deletion.mutate({ id: remove, tid: userTid })
        }}
      />
    </section>
  )
}
