import handler, { createServerEntry } from '@tanstack/react-start/server-entry'

export default createServerEntry({
  async fetch(request) {
    const response = await handler.fetch(request)
    const { pathname } = new URL(request.url)
    if (!pathname.startsWith('/api/')) {
      response.headers.set('cache-control', 'private, no-store')
    }
    return response
  },
})
