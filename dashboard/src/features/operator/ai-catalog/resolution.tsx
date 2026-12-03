import { useMutation, useQuery } from '@tanstack/react-query'
import { t } from 'ttag'
import { ArrowDown, ArrowUp } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { $api, api } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { RequestError } from '../ui'
import { catalogResolution, useInvalidateCatalog } from './catalog-data'
import type { components } from '@/lib/api-schema'
import type { Model } from './catalog-forms'

type Candidate = components['schemas']['ResolvedCandidate']
type ResolvedModel = components['schemas']['ResolvedModel']

export function chainFor(resolved: ResolvedModel): Array<Candidate> {
  return resolved.candidates?.length
    ? resolved.candidates
    : resolved.model
      ? [{ model: resolved.model, priority: 0, supports_images: true }]
      : []
}

interface ChainMove {
  mode: string
  purpose: string
  chain: Array<Candidate>
  from: number
  to: number
}

export function changedPriorities(
  models: Array<Model>,
  { mode, purpose, chain, from, to }: ChainMove,
) {
  const moved = chain[from]
  if (!moved || to < 0 || to >= chain.length || from === to) return []
  const ordered = chain.filter((_, index) => index !== from)
  ordered.splice(to, 0, moved)
  return ordered.flatMap((candidate, priority) => {
    const model = models.find((item) => item.name === candidate.model)
    const role = model?.roles.find(
      (item) => item.mode === mode && item.purpose === purpose,
    )
    if (!model || !role) {
      const name = candidate.model
      throw new Error(
        t`The role assignment for ${name} changed. Refresh the catalog and retry.`,
      )
    }
    if ((role.priority ?? 0) === priority) return []
    return [
      {
        name: model.name,
        roles: model.roles.map((item) =>
          item === role ? { ...item, priority } : item,
        ),
      },
    ]
  })
}

function FailoverBadge() {
  useLocale()
  const flags = $api.useQuery('get', '/v1/operator/feature-flags')
  const rollouts = $api.useQuery('get', '/v1/operator/feature-flags/rollouts')
  const flag = flags.data?.find((item) => item.name === 'ai_model_failover')
  if (!flag) return null
  const rollout = rollouts.data?.find((item) => item.feature === flag.name)
  const percentage = rollout?.current_percentage
  return (
    <Badge variant={flag.value === true ? 'default' : 'outline'}>
      {flag.overridden || percentage === undefined
        ? flag.value === true
          ? t`Global failover on`
          : t`Global failover off`
        : t`Failover rollout at ${percentage}%`}
    </Badge>
  )
}

export function Resolution({ models }: { models: Array<Model> }) {
  const { locale } = useLocale()
  const resolution = useQuery(catalogResolution)
  const invalidate = useInvalidateCatalog()
  const reorder = useMutation({
    mutationFn: async (move: ChainMove) => {
      for (const { name, roles } of changedPriorities(models, move)) {
        const { response, error } = await api.PUT(
          '/v1/operator/ai/catalog/models/{name}',
          {
            params: { path: { name } },
            body: { roles },
          },
        )
        if (!response.ok) {
          const message = new ApiError(response.status, error).message
          throw new Error(t`Could not update ${name}: ${message}`)
        }
      }
    },
    onSettled: invalidate,
  })
  const data = resolution.data

  return (
    <section className="grid min-w-0 gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-lg font-semibold">{t`Role matrix and resolution preview`}</h3>
        <FailoverBadge />
      </div>
      <p className="text-sm text-muted-foreground">{t`The snapshot lists enabled candidates in failover order. Text-only candidates are skipped for images. Move a candidate to update the role’s priorities.`}</p>
      {resolution.isPending && <p role="status">{t`Loading resolution…`}</p>}
      <RequestError error={resolution.error ?? reorder.error} />
      {data && (
        <div
          className="min-w-0 overflow-x-auto rounded-lg border"
          tabIndex={0}
          role="region"
          aria-label={t`Resolved model routing`}
        >
          <table className="w-full border-collapse text-left text-sm">
            <thead className="bg-muted/50">
              <tr>
                <th scope="col" className="px-3 py-2">{t`Mode`}</th>
                {data.purposes.map((purpose) => (
                  <th key={purpose} scope="col" className="px-3 py-2">
                    {purpose}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.modes.map((mode) => (
                <tr key={mode} className="border-t align-top">
                  <th scope="row" className="px-3 py-2">
                    {mode}
                  </th>
                  {data.purposes.map((purpose) => {
                    const resolved = data.per_mode[mode]?.[purpose]
                    const chain = resolved ? chainFor(resolved) : []
                    return (
                      <td key={purpose} className="px-3 py-2">
                        {!resolved && (
                          <span
                            aria-label={t`Purpose unavailable for this mode`}
                          >
                            —
                          </span>
                        )}
                        {resolved && !chain.length && (
                          <Badge variant="destructive">{t`Unassigned`}</Badge>
                        )}
                        {!!chain.length && (
                          <ol className="grid min-w-44 gap-2">
                            {chain.map((candidate, index) => {
                              const name = candidate.model
                              const model = models.find(
                                (item) => item.name === name,
                              )
                              const role = model?.roles.find(
                                (item) =>
                                  item.mode === mode &&
                                  item.purpose === purpose,
                              )
                              const tier = role?.service_tier ?? t`Default`
                              const effort =
                                role?.reasoning_effort ?? t`Default`
                              const context = (
                                candidate.context_window_tokens ??
                                model?.context_window_tokens
                              )?.toLocaleString(locale.replaceAll('_', '-'))
                              const priority = candidate.priority
                              return (
                                <li key={name} className="grid gap-1">
                                  <code className="break-all font-medium">
                                    {name}
                                  </code>
                                  <div className="flex flex-wrap gap-1">
                                    {name === resolved?.model && (
                                      <Badge>{t`Primary`}</Badge>
                                    )}
                                    {!candidate.supports_images && (
                                      <Badge variant="outline">{t`Text only`}</Badge>
                                    )}
                                    <Badge
                                      variant={
                                        context ? 'outline' : 'destructive'
                                      }
                                    >
                                      {context
                                        ? t`${context} tokens`
                                        : t`Context unset`}
                                    </Badge>
                                  </div>
                                  <div className="text-xs text-muted-foreground">{t`Tier: ${tier} · Effort: ${effort}`}</div>
                                  {chain.length > 1 && (
                                    <div className="flex items-center gap-1">
                                      <span className="text-xs text-muted-foreground">{t`Priority ${priority}`}</span>
                                      <Button
                                        size="icon-xs"
                                        variant="ghost"
                                        aria-label={t`Move ${name} earlier`}
                                        disabled={
                                          index === 0 || reorder.isPending
                                        }
                                        onClick={() =>
                                          reorder.mutate({
                                            mode,
                                            purpose,
                                            chain,
                                            from: index,
                                            to: index - 1,
                                          })
                                        }
                                      >
                                        <ArrowUp />
                                      </Button>
                                      <Button
                                        size="icon-xs"
                                        variant="ghost"
                                        aria-label={t`Move ${name} later`}
                                        disabled={
                                          index === chain.length - 1 ||
                                          reorder.isPending
                                        }
                                        onClick={() =>
                                          reorder.mutate({
                                            mode,
                                            purpose,
                                            chain,
                                            from: index,
                                            to: index + 1,
                                          })
                                        }
                                      >
                                        <ArrowDown />
                                      </Button>
                                    </div>
                                  )}
                                </li>
                              )
                            })}
                          </ol>
                        )}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
