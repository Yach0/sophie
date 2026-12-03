import { queryOptions } from '@tanstack/react-query'
import type { components } from '@/lib/api-schema'
import { api } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'

export type ChatLog = components['schemas']['LogResponse']
export type ChatLogsPage = components['schemas']['LogsPageResponse']

export function chatLogsQueryOptions(
  chatIid: string,
  { limit, offset }: { limit: number; offset: number },
) {
  return queryOptions({
    queryKey: ['logs', chatIid, { limit, offset }],
    queryFn: async ({ signal }) => {
      const { data, response, error } = await api.GET(
        '/v1/chats/{chat_iid}/logs',
        {
          params: { path: { chat_iid: chatIid }, query: { limit, offset } },
          signal,
        },
      )
      if (!data) throw new ApiError(response.status, error)
      return data
    },
  })
}
