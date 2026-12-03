import { createIsomorphicFn } from '@tanstack/react-start'
import createClient from 'openapi-fetch'
import createQueryClient from 'openapi-react-query'
import type { paths } from '@/lib/api-schema'
import { fetchWithSession } from './browser'
import { CSRF_HEADER, CSRF_VALUE } from './refresh'
import { fetchForRequest } from './session.server'

const clientOptions = createIsomorphicFn()
  .server(() => ({ baseUrl: 'http://sophie.internal', fetch: fetchForRequest }))
  .client(() => ({ baseUrl: '/api', fetch: fetchWithSession }))

export const api = createClient<paths>({
  ...clientOptions(),
  credentials: 'include',
  headers: { [CSRF_HEADER]: CSRF_VALUE },
})
export const $api = createQueryClient(api)
