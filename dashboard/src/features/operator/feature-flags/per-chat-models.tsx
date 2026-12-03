import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { t } from 'ttag'
import { Badge } from '@/components/ui/badge'
import { Card } from '@/components/ui/card'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { catalogMeta, catalogModels } from '../ai-catalog/catalog-data'
import { Choice, ConfirmAction, RequestError } from '../ui'
import { chatOverridesPath } from './flag-data'
import { ChatFilter, useChatOverrideMutations } from './overrides'
import type { Model } from '../ai-catalog/catalog-forms'

function ModelPin({
  purpose,
  feature,
  chat,
  pinned,
  models,
}: {
  purpose: string
  feature: string
  chat: number
  pinned: string
  models: Array<Model>
}) {
  useLocale()
  const { set, remove } = useChatOverrideMutations()
  const params = { path: { feature, chat_tid: chat } }
  const options = models.map((model) => {
    const name = model.name
    return { value: name, label: model.enabled ? name : t`${name} (disabled)` }
  })
  if (pinned && !options.some((model) => model.value === pinned))
    options.unshift({ value: pinned, label: t`${pinned} (unknown)` })
  if (!pinned) options.unshift({ value: '', label: t`Mode default` })
  return (
    <Card className="flex-row flex-wrap items-end justify-between gap-2 p-3">
      <div className="grid min-w-48 flex-1 gap-1">
        <Choice
          label={t`Model for ${purpose}`}
          value={pinned}
          items={options}
          disabled={set.isPending || remove.isPending}
          onChange={(value) => {
            if (value) set.mutate({ params, body: { value } })
          }}
        />
        <RequestError error={set.error} />
      </div>
      {pinned && (
        <>
          <Badge>{t`Pinned`}</Badge>
          <ConfirmAction
            label={t`Use mode default`}
            title={t`Clear the ${purpose} model pin?`}
            description={t`The chat’s mode will determine model routing for this purpose.`}
            disabled={set.isPending}
            action={() => remove.mutateAsync({ params })}
          />
        </>
      )}
    </Card>
  )
}

export function PerChatModels() {
  useLocale()
  const [chat, setChat] = useState<number>()
  const meta = useQuery(catalogMeta)
  const models = useQuery(catalogModels)
  const overrides = $api.useQuery(
    'get',
    chatOverridesPath,
    { params: { query: { chat_tid: chat } } },
    { enabled: chat !== undefined },
  )
  return (
    <section className="grid gap-3">
      <h3 className="text-lg font-semibold">{t`Per-chat model overrides`}</h3>
      <p className="text-sm text-muted-foreground">{t`A pinned model runs first for this chat and purpose. The mode’s own models remain in the failover chain.`}</p>
      <ChatFilter onLoad={setChat} />
      <RequestError error={meta.error ?? models.error ?? overrides.error} />
      {chat !== undefined &&
        (overrides.isPending || meta.isPending || models.isPending) && (
          <p role="status">{t`Loading model overrides…`}</p>
        )}
      {chat !== undefined &&
        overrides.data &&
        models.data &&
        meta.data &&
        Object.entries(meta.data.model_override_flags).map(
          ([purpose, feature]) => (
            <ModelPin
              key={chat + ':' + purpose}
              chat={chat}
              purpose={purpose}
              feature={feature}
              pinned={String(
                overrides.data.find((item) => item.feature === feature)
                  ?.value ?? '',
              )}
              models={models.data}
            />
          ),
        )}
    </section>
  )
}
