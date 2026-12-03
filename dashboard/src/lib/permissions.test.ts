import { describe, expect, it } from 'vitest'
import {
  canEditSettings,
  canManageGroup,
  canManageMessages,
  getPermissionLevel,
} from './permissions'
import type { Group } from './groups'

function makeGroup(permissions: any): Group {
  return {
    chat_iid: 'test-123',
    title: 'Test Group',
    photo_url: null,
    permissions,
  } as Group
}

describe('getPermissionLevel', () => {
  it('returns "owner" for creator status', () => {
    const group = makeGroup({
      status: 'creator',
      user: {},
      is_anonymous: false,
    })
    expect(getPermissionLevel(group)).toBe('owner')
  })

  it('returns "admin" for administrator status', () => {
    const group = makeGroup({
      status: 'administrator',
      user: {},
      can_change_info: true,
      can_delete_messages: true,
    })
    expect(getPermissionLevel(group)).toBe('admin')
  })

  it('returns "member" for member status', () => {
    const group = makeGroup({ status: 'member', user: {} })
    expect(getPermissionLevel(group)).toBe('member')
  })

  it('returns "restricted" for restricted status', () => {
    const group = makeGroup({ status: 'restricted', user: {}, is_member: true })
    expect(getPermissionLevel(group)).toBe('restricted')
  })

  it('returns "left" for left status', () => {
    const group = makeGroup({ status: 'left', user: {} })
    expect(getPermissionLevel(group)).toBe('left')
  })

  it('returns "banned" for kicked status', () => {
    const group = makeGroup({ status: 'kicked', user: {}, until_date: 0 })
    expect(getPermissionLevel(group)).toBe('banned')
  })

  it('returns "member" when group is undefined', () => {
    expect(getPermissionLevel(undefined)).toBe('member')
  })

  it('returns "member" when permissions is undefined', () => {
    const group = { chat_iid: 'x', title: 'X', photo_url: null } as Group
    expect(getPermissionLevel(group)).toBe('member')
  })
})

describe('canManageGroup', () => {
  it('returns true for owner', () => {
    const group = makeGroup({
      status: 'creator',
      user: {},
      is_anonymous: false,
    })
    expect(canManageGroup(group)).toBe(true)
  })

  it('returns true for admin', () => {
    const group = makeGroup({
      status: 'administrator',
      user: {},
      can_change_info: false,
      can_delete_messages: false,
    })
    expect(canManageGroup(group)).toBe(true)
  })

  it('returns false for member', () => {
    const group = makeGroup({ status: 'member', user: {} })
    expect(canManageGroup(group)).toBe(false)
  })

  it('returns false for restricted', () => {
    const group = makeGroup({ status: 'restricted', user: {}, is_member: true })
    expect(canManageGroup(group)).toBe(false)
  })

  it('returns false for undefined group', () => {
    expect(canManageGroup(undefined)).toBe(false)
  })
})

describe('canEditSettings', () => {
  it('returns true for owner', () => {
    const group = makeGroup({
      status: 'creator',
      user: {},
      is_anonymous: false,
    })
    expect(canEditSettings(group)).toBe(true)
  })

  it('returns true for admin with can_change_info', () => {
    const group = makeGroup({
      status: 'administrator',
      user: {},
      can_change_info: true,
      can_delete_messages: false,
    })
    expect(canEditSettings(group)).toBe(true)
  })

  it('returns false for admin without can_change_info', () => {
    const group = makeGroup({
      status: 'administrator',
      user: {},
      can_change_info: false,
      can_delete_messages: true,
    })
    expect(canEditSettings(group)).toBe(false)
  })

  it('returns false for member', () => {
    const group = makeGroup({ status: 'member', user: {} })
    expect(canEditSettings(group)).toBe(false)
  })

  it('returns false for undefined group', () => {
    expect(canEditSettings(undefined)).toBe(false)
  })
})

describe('canManageMessages', () => {
  it('returns true for owner', () => {
    const group = makeGroup({
      status: 'creator',
      user: {},
      is_anonymous: false,
    })
    expect(canManageMessages(group)).toBe(true)
  })

  it('returns true for admin with can_delete_messages', () => {
    const group = makeGroup({
      status: 'administrator',
      user: {},
      can_change_info: false,
      can_delete_messages: true,
    })
    expect(canManageMessages(group)).toBe(true)
  })

  it('returns false for admin without can_delete_messages', () => {
    const group = makeGroup({
      status: 'administrator',
      user: {},
      can_change_info: true,
      can_delete_messages: false,
    })
    expect(canManageMessages(group)).toBe(false)
  })

  it('returns false for member', () => {
    const group = makeGroup({ status: 'member', user: {} })
    expect(canManageMessages(group)).toBe(false)
  })

  it('returns false for undefined group', () => {
    expect(canManageMessages(undefined)).toBe(false)
  })
})
