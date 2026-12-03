import { z } from 'zod'
import type { ChatLogsPage } from './api'

const pageNumber = z
  .number()
  .int()
  .min(1)
  .max(Math.floor(Number.MAX_SAFE_INTEGER / 100))
  .catch(1)
const pageLimit = z.number().int().min(1).max(100).catch(50)

export function validateLogsSearch(search: Record<string, unknown>) {
  return {
    page: pageNumber.parse(search.page),
    limit: pageLimit.parse(search.limit),
  }
}

export function logPagination({
  offset,
  items,
  total,
  has_more,
}: ChatLogsPage) {
  return {
    first: items.length ? offset + 1 : 0,
    last: items.length ? offset + items.length : 0,
    total,
    canGoBack: offset > 0,
    canGoForward: items.length > 0 && has_more,
  }
}

export function classifyLogEvent(event: string) {
  if (event.includes('unmute')) return 'unmute'
  if (event.includes('mute')) return 'mute'
  if (event.includes('ban')) return 'ban'
  if (event.includes('kick')) return 'kick'
  if (event.includes('settings') || event.includes('rule')) return 'settings'
  if (event.includes('note')) return 'note'
  if (event.includes('warn')) return 'warn'
  return 'default'
}
