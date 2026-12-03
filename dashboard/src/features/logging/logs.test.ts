import { expect, it } from 'vitest'
import { classifyLogEvent, logPagination, validateLogsSearch } from './logs'

it('validates URL page and limit against the logs endpoint bounds', () => {
  expect(validateLogsSearch({})).toEqual({ page: 1, limit: 50 })
  expect(validateLogsSearch({ page: 2, limit: 25 })).toEqual({
    page: 2,
    limit: 25,
  })
  expect(validateLogsSearch({ page: 0, limit: 101 })).toEqual({
    page: 1,
    limit: 50,
  })
  expect(validateLogsSearch({ page: 2.5, limit: 0 })).toEqual({
    page: 1,
    limit: 50,
  })
})

it('uses the returned items, offset, total, and has_more for pagination', () => {
  const item = {
    id: 'one',
    event: 'user_unmuted',
    event_display: 'User unmuted',
    user_id: 1,
    user_name: 'User',
    timestamp: '2026-01-02T03:04:05Z',
    details: {},
  }
  const lastPage = {
    items: [item],
    offset: 50,
    limit: 50,
    total: 51,
    has_more: false,
  }
  expect(logPagination(lastPage)).toEqual({
    first: 51,
    last: 51,
    total: 51,
    canGoBack: true,
    canGoForward: false,
  })
  expect(
    logPagination({ ...lastPage, offset: 0, total: 100, has_more: true }),
  ).toEqual({
    first: 1,
    last: 1,
    total: 100,
    canGoBack: false,
    canGoForward: true,
  })
  expect(logPagination({ ...lastPage, items: [], offset: 100 })).toEqual({
    first: 0,
    last: 0,
    total: 51,
    canGoBack: true,
    canGoForward: false,
  })
})

it('classifies unmute before mute', () => {
  expect(classifyLogEvent('user_unmuted')).toBe('unmute')
  expect(classifyLogEvent('user_muted')).toBe('mute')
})
