import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { t } from 'ttag'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useLocale } from '@/shared/i18n'
import { EditorDialog } from '@/shared/ui/editor-dialog'
import { Choice, LabeledInput, RequestError } from '../ui'
import { openRouterModels, providerModels } from './catalog-data'
import { modelContext } from './context-window'
import type { UpstreamModel } from './catalog-forms'

export function ModelPicker({
  provider,
  onPick,
  onClose,
}: {
  provider: string
  onPick: (model: UpstreamModel) => void
  onClose: () => void
}) {
  const { locale } = useLocale()
  const [source, setSource] = useState<'provider' | 'openrouter'>('provider')
  const [search, setSearch] = useState('')
  const configured = useQuery({
    ...providerModels(provider),
    enabled: source === 'provider',
    staleTime: 300_000,
  })
  const openRouter = useQuery({
    ...openRouterModels,
    enabled: source === 'openrouter',
    staleTime: 300_000,
  })
  const models = source === 'provider' ? configured : openRouter
  const query = search.trim().toLowerCase()
  const matches = models.data?.filter((model) =>
    (model.name + ' ' + model.id).toLowerCase().includes(query),
  )
  const price = (value: number | null | undefined) =>
    value == null
      ? '—'
      : new Intl.NumberFormat(locale.replaceAll('_', '-'), {
          style: 'currency',
          currency: 'USD',
          maximumFractionDigits: 4,
        }).format(value)

  return (
    <EditorDialog title={t`Pick an upstream model`} onClose={onClose}>
      <Choice
        label={t`Model source`}
        value={source}
        onChange={setSource}
        items={[
          { value: 'provider', label: provider },
          { value: 'openrouter', label: t`OpenRouter catalog` },
        ]}
      />
      <LabeledInput
        label={t`Search models by name or ID`}
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />
      {models.isPending && <p role="status">{t`Loading models…`}</p>}
      <RequestError error={models.error} />
      {matches?.length === 0 && (
        <p className="text-sm text-muted-foreground">{t`No models match your search.`}</p>
      )}
      {matches && matches.length > 100 && (
        <p className="text-sm text-muted-foreground">{t`Showing the first 100 matches. Refine the search to see other models.`}</p>
      )}
      <ul className="grid max-h-[45dvh] gap-2 overflow-auto">
        {matches?.slice(0, 100).map((model) => {
          const context = modelContext(model)?.toLocaleString(
            locale.replaceAll('_', '-'),
          )
          const inputPrice = price(model.prompt_price)
          const outputPrice = price(model.completion_price)
          return (
            <li
              key={model.id}
              className="flex items-start justify-between gap-2 rounded-md bg-muted/50 p-2"
            >
              <div className="min-w-0 space-y-1">
                <p className="break-all font-medium">{model.name}</p>
                <code className="block break-all text-xs text-muted-foreground">
                  {model.id}
                </code>
                <div className="flex flex-wrap gap-1">
                  {model.modalities?.map((modality) => (
                    <Badge key={modality} variant="outline">
                      {modality}
                    </Badge>
                  ))}
                  {context && (
                    <Badge variant="outline">{t`${context} tokens`}</Badge>
                  )}
                </div>
                {(model.prompt_price != null ||
                  model.completion_price != null) && (
                  <p className="text-xs text-muted-foreground">{t`Per million tokens: ${inputPrice} input, ${outputPrice} output`}</p>
                )}
              </div>
              <Button
                size="sm"
                onClick={() => onPick(model)}
              >{t`Use model`}</Button>
            </li>
          )
        })}
      </ul>
    </EditorDialog>
  )
}
