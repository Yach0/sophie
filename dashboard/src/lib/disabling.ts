import { $api } from './api'
import type { QueryClient } from '@tanstack/react-query'

export function disabledCommandsQueryOptions(chatId: string) {
  return $api.queryOptions('get', '/disabling/disabled/{chat_iid}', {
    params: { path: { chat_iid: chatId } },
  })
}

export function disableableCommandsQueryOptions() {
  return $api.queryOptions('get', '/disabling/disableable', {})
}

export function invalidateDisabledCommands(
  queryClient: QueryClient,
  chatId: string,
) {
  return queryClient.invalidateQueries({
    queryKey: disabledCommandsQueryOptions(chatId).queryKey,
  })
}
