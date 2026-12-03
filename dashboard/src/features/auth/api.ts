import {
  queryOptions,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'
import type { QueryClient } from '@tanstack/react-query'
import { useRouter } from '@tanstack/react-router'
import type { components } from '@/lib/api-schema'
import { api } from '@/shared/api/client'
import { ApiError, isApiErrorStatus } from '@/shared/api/errors'
import { REFRESH_CONFLICT_BACKOFF } from '@/shared/api/refresh'

export type CurrentUserResponse = components['schemas']['CurrentUserResponse']
export type WidgetLoginData = components['schemas']['TelegramLoginWidgetData']

export function configQueryOptions() {
  return queryOptions({
    queryKey: ['config'],
    staleTime: Infinity,
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET('/v1/config', { signal })
      if (!data) throw new ApiError(response.status, error)
      return data
    },
  })
}

export function sessionQueryOptions() {
  return queryOptions({
    queryKey: ['session'],
    staleTime: 30_000,
    retry: (count, error) =>
      typeof window !== 'undefined' &&
      count < REFRESH_CONFLICT_BACKOFF.length &&
      isApiErrorStatus(error, 409),
    retryDelay: (count) =>
      REFRESH_CONFLICT_BACKOFF[count] ?? REFRESH_CONFLICT_BACKOFF[1],
    queryFn: async ({ signal }): Promise<CurrentUserResponse | null> => {
      const { data, error, response } = await api.GET('/v1/auth/me', { signal })
      if (response.status === 401) return null
      if (!data) throw new ApiError(response.status, error)
      return data
    },
  })
}

export async function requestWidgetNonce(): Promise<void> {
  const { error, response } = await api.POST('/v1/auth/widget/nonce')
  if (!response.ok) throw new ApiError(response.status, error)
}

const signedOut = new WeakSet<QueryClient>()
const tmaExchanges = new WeakMap<
  QueryClient,
  Promise<CurrentUserResponse | null>
>()

export function exchangeTmaSession(
  queryClient: QueryClient,
  initData: string,
): Promise<CurrentUserResponse | null | undefined> {
  if (signedOut.has(queryClient)) return Promise.resolve(undefined)
  const exchange = tmaExchanges.get(queryClient)
  if (exchange) return exchange

  const login = (async () => {
    const { error, response } = await api.POST('/v1/auth/login/tma', {
      body: { initData },
    })
    if (!response.ok) throw new ApiError(response.status, error)
    return reloadSession(queryClient)
  })().finally(() => tmaExchanges.delete(queryClient))
  tmaExchanges.set(queryClient, login)
  return login
}

export async function reloadSession(
  queryClient: QueryClient,
): Promise<CurrentUserResponse | null> {
  const options = sessionQueryOptions()
  await queryClient.invalidateQueries({
    queryKey: options.queryKey,
    refetchType: 'none',
  })
  return queryClient.fetchQuery(options)
}

export function useOperatorLoginMutation() {
  const queryClient = useQueryClient()
  return useMutation({
    gcTime: 0,
    mutationFn: async (body: components['schemas']['OperatorLoginRequest']) => {
      const { error, response } = await api.POST('/v1/auth/login/operator', {
        body,
      })
      if (!response.ok) throw new ApiError(response.status, error)
      return reloadSession(queryClient)
    },
  })
}

export function useWidgetLoginMutation() {
  const queryClient = useQueryClient()
  return useMutation({
    gcTime: 0,
    retry: false,
    mutationFn: async (body: WidgetLoginData) => {
      const { error, response } = await api.POST('/v1/auth/login/widget', {
        body,
      })
      if (!response.ok) throw new ApiError(response.status, error)
      return reloadSession(queryClient)
    },
  })
}

export function useTmaLoginMutation() {
  const queryClient = useQueryClient()
  return useMutation({
    gcTime: 0,
    mutationFn: (initData: string) => exchangeTmaSession(queryClient, initData),
  })
}

function useSessionEnd(path: '/v1/auth/logout' | '/v1/auth/logout-all') {
  const queryClient = useQueryClient()
  const router = useRouter()
  return useMutation({
    mutationFn: async () => {
      const { error, response } = await api.POST(path)
      if (!response.ok) throw new ApiError(response.status, error)
    },
    onSuccess: async () => {
      signedOut.add(queryClient)
      queryClient.clear()
      await router.navigate({ to: '/login', search: {}, replace: true })
      await router.invalidate()
    },
  })
}

export function useLogoutMutation() {
  return useSessionEnd('/v1/auth/logout')
}

export function useLogoutAllMutation() {
  return useSessionEnd('/v1/auth/logout-all')
}
