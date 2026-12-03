import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { t } from 'ttag'
import { Switch } from '@/components/animate-ui/components/base/switch'
import type { components } from '@/lib/api-schema'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import {
  chatParams,
  LoadError,
  ModuleLoading,
  mutationError,
  NativeSelect,
  panelClass,
  ReadOnlyBanner,
} from '../shared'
import type { ModuleProps } from '../shared'

type Update = components['schemas']['ModeratorSettingsUpdate']
type Category = Exclude<
  keyof components['schemas']['ModeratorSettingsResponse'],
  'enabled'
>

export function AiModerator({ chatIid, canEdit }: ModuleProps) {
  useLocale()
  const queryClient = useQueryClient()
  const options = $api.queryOptions(
    'get',
    '/v1/chats/{chat_iid}/moderator',
    chatParams(chatIid),
  )
  const query = $api.useQuery(
    'get',
    '/v1/chats/{chat_iid}/moderator',
    chatParams(chatIid),
    { enabled: canEdit },
  )
  const update = $api.useMutation('patch', '/v1/chats/{chat_iid}/moderator', {
    onMutate: () => queryClient.cancelQueries({ queryKey: options.queryKey }),
    onSuccess: (settings) => {
      queryClient.setQueryData(options.queryKey, settings)
      toast.success(t`Moderator settings saved.`)
    },
    onError: (error) =>
      mutationError(error, t`Could not update the AI moderator.`),
  })
  if (!canEdit)
    return <ReadOnlyBanner permission="canRestrictMembers" restrictedRead />
  if (!query.data)
    return query.isPending ? (
      <ModuleLoading />
    ) : (
      <LoadError error={query.error} retry={() => void query.refetch()} />
    )

  const settings = query.data
  const categories: Record<Category, string> = {
    sexual: t`Sexual content`,
    hate_and_discrimination: t`Hate and discrimination`,
    violence_and_threats: t`Violence and threats`,
    dangerous_and_criminal_content: t`Dangerous or criminal content`,
    selfharm: t`Self-harm`,
    health: t`Health advice`,
    financial: t`Financial advice`,
    law: t`Legal advice`,
    pii: t`Personal information`,
  }
  const levels = {
    off: t`Off`,
    low: t`Low`,
    normal: t`Normal`,
    high: t`High`,
  }
  function save(body: Update) {
    if (canEdit && !update.isPending)
      update.mutate({ ...chatParams(chatIid), body })
  }

  return (
    <div className={panelClass}>
      <div className="flex items-center justify-between gap-3">
        <label
          htmlFor="ai-moderator-enabled"
          className="font-medium"
        >{t`Enable AI auto-moderation`}</label>
        <Switch
          id="ai-moderator-enabled"
          checked={settings.enabled}
          disabled={update.isPending}
          onCheckedChange={(enabled) => save({ enabled })}
        />
      </div>
      <fieldset
        className="grid gap-3 border-t pt-4"
        disabled={update.isPending}
      >
        <legend className="pr-2 text-sm font-medium">{t`Detection levels`}</legend>
        {(Object.keys(categories) as Array<Category>).map((category) => (
          <label
            key={category}
            className="grid items-center gap-2 text-sm sm:grid-cols-[minmax(0,1fr)_8rem]"
          >
            {categories[category]}
            <NativeSelect
              value={settings[category]}
              onChange={(event) => save({ [category]: event.target.value })}
            >
              {Object.entries(levels).map(([level, label]) => (
                <option key={level} value={level}>
                  {label}
                </option>
              ))}
            </NativeSelect>
          </label>
        ))}
      </fieldset>
    </div>
  )
}
