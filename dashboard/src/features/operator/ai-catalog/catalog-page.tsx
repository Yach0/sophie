import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { ngettext, msgid, t } from 'ttag'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { PerChatModels } from '../feature-flags/per-chat-models'
import { RequestError } from '../ui'
import {
  catalogMeta,
  catalogModels,
  catalogProviders,
  catalogStatus,
  useInvalidateCatalog,
} from './catalog-data'
import { ImportExport } from './import-export'
import { Models } from './models'
import { Providers } from './providers'
import { Resolution } from './resolution'

export function CatalogHeader() {
  const { locale } = useLocale()
  const client = useQueryClient()
  const status = useQuery(catalogStatus)
  const [reloaded, setReloaded] = useState<number>()
  const invalidate = useInvalidateCatalog()
  const reload = $api.useMutation('post', '/v1/operator/ai/catalog/reload', {
    onSuccess: async (data) => {
      client.setQueryData(catalogStatus.queryKey, data)
      setReloaded(Date.now())
      await invalidate()
    },
  })
  const version = status.data?.version || t`Initial`
  const providers = status.data?.providers ?? 0
  const models = status.data?.models ?? 0
  const roles = status.data?.roles ?? 0
  const dates = new Intl.DateTimeFormat(locale.replaceAll('_', '-'), {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
  const checkedAt = status.dataUpdatedAt
    ? dates.format(status.dataUpdatedAt)
    : undefined
  const reloadedAt = reloaded ? dates.format(reloaded) : undefined

  return (
    <Card className="gap-3 p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="grid min-w-0 gap-1">
          <h2 className="text-xl font-semibold">{t`AI catalog`}</h2>
          {status.isPending && (
            <p role="status">{t`Loading snapshot status…`}</p>
          )}
          {status.data && (
            <>
              <p className="break-all">{t`Snapshot version ${version}`}</p>
              <ul className="flex flex-wrap gap-x-3 text-muted-foreground">
                <li>
                  {ngettext(
                    msgid`${providers} provider`,
                    `${providers} providers`,
                    providers,
                  )}
                </li>
                <li>
                  {ngettext(msgid`${models} model`, `${models} models`, models)}
                </li>
                <li>
                  {ngettext(msgid`${roles} role`, `${roles} roles`, roles)}
                </li>
              </ul>
            </>
          )}
          {checkedAt && (
            <p className="text-xs text-muted-foreground">{t`Status checked ${checkedAt}`}</p>
          )}
          {reloadedAt && (
            <p
              role="status"
              className="text-xs text-muted-foreground"
            >{t`Snapshot reloaded ${reloadedAt}`}</p>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <ImportExport />
          <Button disabled={reload.isPending} onClick={() => reload.mutate({})}>
            {reload.isPending ? t`Reloading…` : t`Reload snapshot`}
          </Button>
        </div>
      </div>
      <RequestError error={status.error ?? reload.error} />
    </Card>
  )
}

export function CatalogPage() {
  useLocale()
  const meta = useQuery(catalogMeta)
  const models = useQuery(catalogModels)
  const providers = useQuery(catalogProviders)

  return (
    <div className="grid min-w-0 gap-6">
      <CatalogHeader />
      {(meta.isPending || models.isPending || providers.isPending) && (
        <p role="status">{t`Loading catalog…`}</p>
      )}
      <RequestError error={meta.error ?? models.error ?? providers.error} />
      <Resolution models={models.data ?? []} />
      {meta.data && providers.data && (
        <Providers providers={providers.data} meta={meta.data} />
      )}
      {meta.data && providers.data && models.data && (
        <Models
          models={models.data}
          providers={providers.data}
          meta={meta.data}
        />
      )}
      {meta.data && models.data && <PerChatModels />}
    </div>
  )
}
