import { queryOptions } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import { ApiError } from '@/shared/api/errors'

export function filterActionCatalogOptions() {
  return queryOptions({
    queryKey: ['get', '/v1/catalog/filter-actions'],
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET(
        '/v1/catalog/filter-actions',
        { signal },
      )
      if (!data) throw new ApiError(response.status, error)
      return data
    },
    retry: retryFilterQuery,
  })
}

export function retryFilterQuery(count: number, error: unknown): boolean {
  return !isFiltersUnavailable(error) && count < 2
}

export function isFiltersUnavailable(error: unknown): boolean {
  return error instanceof ApiError && [403, 404, 503].includes(error.status)
}
