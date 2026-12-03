const forwardedHeaders = [
  'cookie',
  'authorization',
  'content-type',
  'accept',
  'accept-language',
  'x-requested-with',
  'x-sophie-embed',
  'x-forwarded-for',
  'x-real-ip',
  'user-agent',
  'range',
  'if-range',
  'if-none-match',
  'if-modified-since',
]

export function upstreamUrl(pathname: string, search: string): URL {
  const url = new URL(process.env.API_INTERNAL_URL || 'http://127.0.0.1:8075')
  url.pathname = url.pathname.replace(/\/$/, '') + pathname
  url.search = search
  url.hash = ''
  return url
}

export function proxyHeaders(source: Headers): Headers {
  const headers = new Headers()
  for (const name of forwardedHeaders) {
    const value = source.get(name)
    if (value !== null) headers.set(name, value)
  }
  return headers
}

export async function proxyApiRequest(request: Request): Promise<Response> {
  const { pathname, search } = new URL(request.url)
  const init: RequestInit & { duplex: 'half' } = {
    method: request.method,
    headers: proxyHeaders(request.headers),
    body: request.body,
    duplex: 'half',
    redirect: 'manual',
    signal: request.signal,
  }

  let response: Response
  try {
    response = await fetch(upstreamUrl(pathname.slice(4) || '/', search), init)
  } catch (error) {
    if (request.signal.aborted) throw error
    return Response.json(
      {
        code: 'bad_gateway',
        message: 'Sophie REST is unavailable',
        detail: null,
      },
      { status: 502, headers: { 'cache-control': 'no-store' } },
    )
  }

  const headers = new Headers(response.headers)
  for (const name of (headers.get('connection') ?? '').split(',')) {
    if (name.trim()) headers.delete(name.trim())
  }
  for (const name of [
    'connection',
    'keep-alive',
    'proxy-authenticate',
    'proxy-authorization',
    'te',
    'trailer',
    'transfer-encoding',
    'upgrade',
  ]) {
    headers.delete(name)
  }
  // Fetch decompresses upstream bodies before exposing the stream.
  if (headers.has('content-encoding')) {
    headers.delete('content-encoding')
    headers.delete('content-length')
  }
  headers.delete('set-cookie')
  for (const cookie of response.headers.getSetCookie()) {
    headers.append('set-cookie', cookie)
  }
  if (pathname.startsWith('/api/v1/auth/'))
    headers.set('cache-control', 'no-store')

  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  })
}
