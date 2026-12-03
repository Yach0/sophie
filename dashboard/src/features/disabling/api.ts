import {
  queryOptions,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'
import { toast } from 'sonner'
import { t } from 'ttag'
import type { components } from '@/lib/api-schema'
import { api } from '@/shared/api/client'
import { ApiError, getApiErrorMessage } from '@/shared/api/errors'

const disablingPath = '/v1/chats/{chat_iid}/disabling'
type DisabledCommands = components['schemas']['DisabledResponse']

export function disableableCommandsQueryOptions() {
  return queryOptions({
    queryKey: ['catalog', 'disableable'],
    staleTime: Infinity,
    queryFn: async ({ signal }) => {
      const { data, response, error } = await api.GET(
        '/v1/catalog/disableable',
        {
          signal,
        },
      )
      if (!data) throw new ApiError(response.status, error)
      return data
    },
  })
}

export function disabledCommandsQueryOptions(chatIid: string) {
  return queryOptions({
    queryKey: ['disabling', chatIid],
    queryFn: async ({ signal }) => {
      const { data, response, error } = await api.GET(disablingPath, {
        params: { path: { chat_iid: chatIid } },
        signal,
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
  })
}

export function useUpdateDisabledCommandsMutation(chatIid: string) {
  const queryClient = useQueryClient()
  const { queryKey } = disabledCommandsQueryOptions(chatIid)

  return useMutation({
    mutationKey: queryKey,
    mutationFn: async (disabled: Array<string>) => {
      const { data, response, error } = await api.PUT(disablingPath, {
        params: { path: { chat_iid: chatIid } },
        body: { disabled },
      })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
    onMutate: async (disabled) => {
      await queryClient.cancelQueries({ queryKey })
      const previous = queryClient.getQueryData<DisabledCommands>(queryKey)
      queryClient.setQueryData<DisabledCommands>(queryKey, { disabled })
      return previous
    },
    onSuccess: (data) => {
      queryClient.setQueryData(queryKey, data)
      toast.success(t`Commands updated.`)
    },
    onError: (error, _, previous) => {
      if (previous) queryClient.setQueryData(queryKey, previous)
      else queryClient.removeQueries({ queryKey })
      toast.error(getApiErrorMessage(error, t`Could not update commands.`))
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  })
}
