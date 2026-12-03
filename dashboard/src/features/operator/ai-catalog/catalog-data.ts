import { useQueryClient } from '@tanstack/react-query'
import { $api } from '@/shared/api/client'

export const catalogMeta = $api.queryOptions(
  'get',
  '/v1/operator/ai/catalog/meta',
)
export const catalogModels = $api.queryOptions(
  'get',
  '/v1/operator/ai/catalog/models',
)
export const catalogProviders = $api.queryOptions(
  'get',
  '/v1/operator/ai/catalog/providers',
)
export const catalogStatus = $api.queryOptions(
  'get',
  '/v1/operator/ai/catalog/status',
)
export const catalogResolution = $api.queryOptions(
  'get',
  '/v1/operator/ai/catalog/resolution',
)
export const openRouterModels = $api.queryOptions(
  'get',
  '/v1/operator/ai/catalog/openrouter/models',
)

export function providerModels(name: string) {
  return $api.queryOptions(
    'get',
    '/v1/operator/ai/catalog/providers/{name}/models',
    {
      params: { path: { name } },
    },
  )
}

export function useInvalidateCatalog() {
  const queryClient = useQueryClient()
  return () =>
    queryClient.invalidateQueries({
      predicate: ({ queryKey }) =>
        queryKey[0] === 'get' &&
        typeof queryKey[1] === 'string' &&
        (queryKey[1].startsWith('/v1/operator/ai/catalog/') ||
          queryKey[1] === '/v1/operator/feature-flags'),
    })
}
