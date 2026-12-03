import { Tabs } from '@base-ui/react/tabs'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { t } from 'ttag'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { ConfirmAction, LabeledInput, RequestError } from '../ui'
import {
  describeValue,
  flagsQuery,
  rolloutsQuery,
  useInvalidateFlags,
} from './flag-data'
import { ChatOverrides, RoleOverrides } from './overrides'
import { PerChatModels } from './per-chat-models'
import { ActiveRollouts, RolloutEditor } from './rollouts'
import { InlineFlagValue } from './value-editor'
import type { Flag, Rollout } from './flag-data'

function GlobalFlagRow({
  flag,
  rollout,
  onRollout,
}: {
  flag: Flag
  rollout?: Rollout
  onRollout: () => void
}) {
  useLocale()
  const invalidate = useInvalidateFlags()
  const set = $api.useMutation('put', '/v1/operator/feature-flags/{feature}', {
    onSuccess: invalidate,
  })
  const reset = $api.useMutation(
    'delete',
    '/v1/operator/feature-flags/{feature}',
    { onSuccess: invalidate },
  )
  const feature = flag.name
  const params = { path: { feature } }
  const value = describeValue(flag.default)
  const percentage = rollout?.current_percentage

  return (
    <Card className="flex-row flex-wrap items-center justify-between gap-3 p-3">
      <div className="min-w-0 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <code className="break-all font-medium">{feature}</code>
          {flag.overridden && <Badge>{t`Overridden`}</Badge>}
          {percentage !== undefined && (
            <Badge variant="outline">{t`Rollout at ${percentage}%`}</Badge>
          )}
        </div>
        <p className="text-muted-foreground">{t`Default: ${value}`}</p>
      </div>
      <div className="flex flex-wrap items-end gap-2">
        <InlineFlagValue
          flag={flag}
          key={String(flag.value)}
          value={flag.value}
          pending={set.isPending || reset.isPending}
          error={set.error}
          onSave={(next) => set.mutateAsync({ params, body: { value: next } })}
        />
        <Button
          variant="outline"
          size="sm"
          onClick={onRollout}
        >{t`Rollout`}</Button>
        {flag.overridden && (
          <ConfirmAction
            label={t`Reset`}
            title={t`Reset ${feature} to its default?`}
            description={t`This clears the global override. Existing role and chat overrides and rollout assignments still apply.`}
            disabled={set.isPending}
            action={() => reset.mutateAsync({ params })}
          />
        )}
      </div>
    </Card>
  )
}

function GlobalFlags({ flags }: { flags: Array<Flag> }) {
  useLocale()
  const [search, setSearch] = useState('')
  const [overriddenOnly, setOverriddenOnly] = useState(false)
  const [rolloutFeature, setRolloutFeature] = useState<string>()
  const rollouts = useQuery(rolloutsQuery)
  const matches = flags.filter(
    (flag) =>
      (!overriddenOnly || flag.overridden) &&
      flag.name.toLowerCase().includes(search.trim().toLowerCase()),
  )
  const editing = flags.find((flag) => flag.name === rolloutFeature)
  const rolloutByFeature = new Map(
    rollouts.data?.map((rollout) => [rollout.feature, rollout]),
  )

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-48 flex-1">
          <LabeledInput
            label={t`Search feature flags`}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>
        <label className="flex h-9 items-center gap-2 text-sm">
          <Switch
            nativeButton
            type="button"
            checked={overriddenOnly}
            onCheckedChange={setOverriddenOnly}
          />
          {t`Overridden only`}
        </label>
      </div>
      {rollouts.isPending && <p role="status">{t`Loading rollouts…`}</p>}
      <RequestError error={rollouts.error} />
      {rollouts.data && (
        <ActiveRollouts rollouts={rollouts.data} onEdit={setRolloutFeature} />
      )}
      <section className="grid gap-2">
        <h3 className="font-semibold">{t`Global flags`}</h3>
        {!matches.length && (
          <p className="text-sm text-muted-foreground">{t`No flags match your filters.`}</p>
        )}
        {matches.map((flag) => (
          <GlobalFlagRow
            key={flag.name}
            flag={flag}
            rollout={rolloutByFeature.get(flag.name)}
            onRollout={() => setRolloutFeature(flag.name)}
          />
        ))}
      </section>
      {editing && (
        <RolloutEditor
          flag={editing}
          current={rolloutByFeature.get(editing.name)}
          onClose={() => setRolloutFeature(undefined)}
        />
      )}
    </div>
  )
}

export function FeatureFlagsPage() {
  useLocale()
  const flags = useQuery(flagsQuery)

  return (
    <section className="grid gap-4">
      <h2 className="text-xl font-semibold">{t`Feature flags`}</h2>
      {flags.isPending && <p role="status">{t`Loading feature flags…`}</p>}
      <RequestError error={flags.error} />
      {flags.data && (
        <Tabs.Root defaultValue="global" className="grid gap-4">
          <Tabs.List
            className="flex flex-wrap gap-1"
            aria-label={t`Feature flag views`}
          >
            {[
              { value: 'global', label: t`Global flags and rollouts` },
              { value: 'roles', label: t`Role overrides` },
              { value: 'chats', label: t`Chat overrides` },
              { value: 'models', label: t`Per-chat models` },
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
          <Tabs.Panel value="global">
            <GlobalFlags flags={flags.data} />
          </Tabs.Panel>
          <Tabs.Panel value="roles">
            <RoleOverrides flags={flags.data} />
          </Tabs.Panel>
          <Tabs.Panel value="chats">
            <ChatOverrides flags={flags.data} />
          </Tabs.Panel>
          <Tabs.Panel value="models">
            <PerChatModels />
          </Tabs.Panel>
        </Tabs.Root>
      )}
    </section>
  )
}
