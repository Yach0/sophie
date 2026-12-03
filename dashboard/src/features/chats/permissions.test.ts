import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ChatResponse } from './api'
import { lastChatStorage } from './last-chat'
import {
  canChangeInfo,
  canManageChat,
  canRestrictMembers,
  getChatPermissions,
  isChatOwner,
} from './permissions'

const user = { id: 42, is_bot: false, first_name: 'Test' }
const chat = (permissions: ChatResponse['permissions']): ChatResponse => ({
  chat_iid: 'abc',
  chat_tid: -123,
  title: 'Chat',
  username: null,
  photo_url: null,
  permissions,
})

describe('chat permissions', () => {
  it('grants full permissions to an owner and lets operators bypass membership', () => {
    const owner = chat({ user, status: 'creator', is_anonymous: false })
    const nonMember = chat({ user, status: 'left' })
    expect(isChatOwner(owner)).toBe(true)
    expect(isChatOwner(nonMember)).toBe(false)
    expect(getChatPermissions(nonMember, true)).toEqual({
      role: 'operator',
      isChatOwner: true,
      canManageChat: true,
      canChangeInfo: true,
      canRestrictMembers: true,
      canDeleteMessages: true,
    })
  })

  it('keeps administrator capabilities distinct', () => {
    const admin = chat({
      status: 'administrator',
      user,
      can_be_edited: false,
      is_anonymous: false,
      can_change_info: false,
      can_restrict_members: true,
      can_manage_chat: true,
      can_delete_messages: false,
      can_manage_video_chats: false,
      can_promote_members: false,
      can_invite_users: false,
      can_post_stories: false,
      can_edit_stories: false,
      can_delete_stories: false,
      can_send_welcome_messages: false,
    })
    expect(getChatPermissions(admin).role).toBe('admin')
    expect(canManageChat(admin)).toBe(true)
    expect(canChangeInfo(admin)).toBe(false)
    expect(canRestrictMembers(admin)).toBe(true)
    expect(isChatOwner(admin)).toBe(false)
  })
})

describe('last visited chat preference', () => {
  afterEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('persists the selected chat ID', () => {
    expect(lastChatStorage.get()).toBeNull()
    lastChatStorage.set('abc')
    expect(lastChatStorage.get()).toBe('abc')
  })

  it('tolerates blocked browser storage', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('Storage denied', 'SecurityError')
    })
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('Storage denied', 'SecurityError')
    })
    expect(() => lastChatStorage.set('abc')).not.toThrow()
    expect(lastChatStorage.get()).toBeNull()
  })
})
