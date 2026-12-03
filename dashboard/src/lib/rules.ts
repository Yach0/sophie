import { $api } from './api'
import type { QueryClient } from '@tanstack/react-query'

export function rulesQueryOptions(chatId: string) {
  return $api.queryOptions('get', '/rules/{chat_iid}', {
    params: { path: { chat_iid: chatId } },
  })
}

export function invalidateRules(queryClient: QueryClient, chatId: string) {
  return queryClient.invalidateQueries({
    queryKey: rulesQueryOptions(chatId).queryKey,
  })
}
