import { createFileRoute } from '@tanstack/react-router'
import { proxyApiRequest } from '@/shared/api/upstream.server'

export const Route = createFileRoute('/api/$')({
  server: {
    handlers: {
      GET: ({ request }) => proxyApiRequest(request),
      POST: ({ request }) => proxyApiRequest(request),
      PUT: ({ request }) => proxyApiRequest(request),
      PATCH: ({ request }) => proxyApiRequest(request),
      DELETE: ({ request }) => proxyApiRequest(request),
      OPTIONS: ({ request }) => proxyApiRequest(request),
      HEAD: ({ request }) => proxyApiRequest(request),
    },
  },
})
