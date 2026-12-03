import { $api } from './api'
import { useGroup } from './group-context'

export function useDisabledCommands() {
  const { selectedGroupId, isResolvingSelectedGroup } = useGroup()

  const query = $api.useQuery(
    'get',
    '/disabling/disabled/{chat_iid}',
    {
      params: { path: { chat_iid: selectedGroupId ?? '' } },
    },
    {
      enabled: !!selectedGroupId,
    },
  )

  return { ...query, selectedGroupId, isResolvingSelectedGroup }
}

export function useDisableableCommands() {
  return $api.useQuery('get', '/disabling/disableable', {}, { enabled: true })
}
