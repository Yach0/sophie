export const CSRF_HEADER = 'X-Requested-With'
export const CSRF_VALUE = 'SophieHub'
export const REFRESH_PATH = '/v1/auth/refresh'
export const REFRESH_CONFLICT_BACKOFF = [150, 400] as const

type RefreshResult = 'refreshed' | 'rejected' | 'conflict'

type Send = (request: Request) => Promise<Response>

export function withSessionRefresh(
  send: Send,
  refresh: () => Promise<RefreshResult>,
): Send {
  let pending: Promise<void> | undefined
  let completed = 0
  let lastResult: RefreshResult = 'rejected'

  return async (request) => {
    const { pathname } = new URL(request.url)
    if (
      pathname.endsWith(REFRESH_PATH) ||
      pathname.endsWith('/v1/auth/widget/nonce') ||
      pathname.includes('/v1/auth/login/')
    ) {
      return send(request)
    }

    const retry = request.clone()
    const generation = completed
    const response = await send(request)
    if (response.status !== 401 || retry.signal.aborted) return response

    if (generation === completed) {
      pending ??= refresh()
        .catch(() => 'rejected' as const)
        .then((result) => {
          lastResult = result
          completed += 1
        })
        .finally(() => {
          pending = undefined
        })
      await pending
    }

    if (lastResult === 'rejected' || request.signal.aborted) return response
    void response.body?.cancel()
    if (lastResult === 'conflict') return new Response(null, { status: 409 })
    return send(retry)
  }
}
