import { createIsomorphicFn } from '@tanstack/react-start'
import { redirect } from '@tanstack/react-router'
import type { QueryClient } from '@tanstack/react-query'
import { isApiErrorStatus } from '@/shared/api/errors'
import { getTMAEnvironment } from '@/shared/tma/environment'
import { exchangeTmaSession, sessionQueryOptions } from './api'
import type { CurrentUserResponse } from './api'

export function safeRedirect(value: unknown): string | undefined {
  if (
    typeof value !== 'string' ||
    !value.startsWith('/') ||
    value.startsWith('//')
  )
    return undefined
  if (
    value.includes('\\') ||
    [...value].some((char) => char <= ' ' || char === '\x7f')
  )
    return undefined
  const destination = new URL(value, 'https://sophie.invalid')
  let path: string
  try {
    path = decodeURIComponent(destination.pathname)
  } catch {
    return undefined
  }
  if (path.startsWith('//') || path.includes('\\')) return undefined
  if (/^\/(?:api|login|login-op|widget-login)(?:\/|$)/.test(path))
    return undefined
  return destination.pathname + destination.search + destination.hash
}

export function validateAuthSearch(search: Record<string, unknown>): {
  redirect?: string
  embed_cookie_blocked?: 1
} {
  return {
    redirect: safeRedirect(search.redirect),
    embed_cookie_blocked:
      search.embed_cookie_blocked === 1 || search.embed_cookie_blocked === '1'
        ? 1
        : undefined,
  }
}

export async function requireAnonymous(
  queryClient: QueryClient,
  destination: unknown,
): Promise<void> {
  if (await queryClient.fetchQuery(sessionQueryOptions())) {
    throw redirect({ href: safeRedirect(destination) ?? '/', replace: true })
  }
}

const readTma = createIsomorphicFn().client(getTMAEnvironment)

export async function requireSession(
  queryClient: QueryClient,
  href: string,
): Promise<CurrentUserResponse> {
  let session: CurrentUserResponse | null | undefined =
    await queryClient.fetchQuery(sessionQueryOptions())
  let embedCookieBlocked = false
  if (!session) {
    const telegram = await readTma()
    if (telegram?.initData) {
      try {
        session = await exchangeTmaSession(queryClient, telegram.initData)
        embedCookieBlocked = session === null
      } catch (error) {
        if (!isApiErrorStatus(error, 401) && !isApiErrorStatus(error, 403))
          throw error
      }
    }
  }
  if (!session)
    throw redirect({
      to: '/login',
      search: {
        redirect: safeRedirect(href),
        embed_cookie_blocked: embedCookieBlocked ? 1 : undefined,
      },
      replace: true,
    })
  return session
}
