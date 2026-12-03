import { $api } from './api'
import { useGroup } from './group-context'
import type { QueryClient } from '@tanstack/react-query'

export function moderatorSettingsQueryOptions(chatId: string) {
  return $api.queryOptions('get', '/moderator/{chat_iid}', {
    params: { path: { chat_iid: chatId } },
  })
}

export function invalidateModeratorSettings(
  queryClient: QueryClient,
  chatId: string,
) {
  return queryClient.invalidateQueries({
    queryKey: moderatorSettingsQueryOptions(chatId).queryKey,
  })
}

export function useModeratorSettings() {
  const { selectedGroupId } = useGroup()

  const query = $api.useQuery(
    'get',
    '/moderator/{chat_iid}',
    {
      params: { path: { chat_iid: selectedGroupId ?? '' } },
    },
    {
      enabled: !!selectedGroupId,
    },
  )

  return { ...query, selectedGroupId }
}
