import { Tabs } from '@base-ui/react/tabs'
import { t } from 'ttag'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { FederationBans } from './bans'
import { FederationChats, FederationSubscriptions } from './connections'
import { federationParams } from './federation-data'
import { FederationError } from './federation-ui'
import { Overview } from './overview'

export function FederationDetail({
  fedId,
  userId,
  operator,
  onDeleted,
}: {
  fedId: string
  userId: string
  operator: boolean
  onDeleted: () => Promise<unknown>
}) {
  useLocale()
  const detail = $api.useQuery('get', '/v1/federations/{fed_id}', {
    params: federationParams(fedId),
  })
  if (!detail.data)
    return (
      <>
        {detail.isPending && <p role="status">{t`Loading federation…`}</p>}
        <FederationError error={detail.error} />
      </>
    )
  const federation = detail.data
  const owner = operator || federation.creator_iid === userId

  return (
    <section className="grid min-w-0 gap-3">
      <h2 className="break-all text-xl font-semibold">{federation.fed_name}</h2>
      <FederationError error={detail.error} />
      <Tabs.Root defaultValue="overview" className="grid gap-4">
        <Tabs.List
          className="flex flex-wrap gap-1"
          aria-label={t`Federation sections`}
        >
          {[
            { value: 'overview', label: t`Overview` },
            { value: 'chats', label: t`Chats` },
            { value: 'bans', label: t`Bans` },
            { value: 'subscriptions', label: t`Subscriptions` },
          ].map(({ value, label }) => (
            <Tabs.Tab
              key={value}
              value={value}
              className="rounded-md border px-3 py-2 text-sm font-medium hover:bg-muted focus-visible:outline-ring data-active:border-primary data-active:bg-muted"
            >
              {label}
            </Tabs.Tab>
          ))}
        </Tabs.List>
        <Tabs.Panel value="overview">
          <Overview
            federation={federation}
            owner={owner}
            onDeleted={onDeleted}
          />
        </Tabs.Panel>
        <Tabs.Panel value="chats">
          <FederationChats
            federation={federation}
            owner={owner}
            operator={operator}
          />
        </Tabs.Panel>
        <Tabs.Panel value="bans">
          <FederationBans fedId={fedId} />
        </Tabs.Panel>
        <Tabs.Panel value="subscriptions">
          <FederationSubscriptions federation={federation} owner={owner} />
        </Tabs.Panel>
      </Tabs.Root>
    </section>
  )
}
