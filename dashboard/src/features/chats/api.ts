import {
  queryOptions,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'
import { useRouter } from '@tanstack/react-router'
import type { components } from '@/lib/api-schema'
import { api } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'

// OpenAPI's Telegram models include unknown extension fields. Route context
// can use the typed JSON fields, including the original membership details.
type KnownFields<Value> = Value extends object
  ? {
      [Key in keyof Value as string extends Key ? never : Key]: KnownFields<
        Value[Key]
      >
    }
  : Value

export type ChatResponse = KnownFields<components['schemas']['ChatResponse']>

export function chatsQueryOptions() {
  return queryOptions({
    queryKey: ['chats'],
    queryFn: async ({ signal }): Promise<Array<ChatResponse>> => {
      const { data, error, response } = await api.GET('/v1/chats', { signal })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
  })
}

export function useSyncChatsMutation() {
  const queryClient = useQueryClient()
  const router = useRouter()
  return useMutation({
    mutationFn: async (chatIid?: string) => {
      const { error, response } = await api.POST('/v1/chats/sync', {
        body: chatIid ? { chat_iid: chatIid } : {},
      })
      if (!response.ok) throw new ApiError(response.status, error)
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: chatsQueryOptions().queryKey,
      })
      await router.invalidate()
    },
  })
}
