import type { ChatResponse } from './api'

export interface ChatPermissions {
  role:
    | 'operator'
    | 'owner'
    | 'admin'
    | 'member'
    | 'restricted'
    | 'left'
    | 'banned'
  isChatOwner: boolean
  canManageChat: boolean
  canChangeInfo: boolean
  canRestrictMembers: boolean
  canDeleteMessages: boolean
}

export function getChatPermissions(
  chat: ChatResponse,
  isOperator = false,
): ChatPermissions {
  const permissions = chat.permissions
  const status = permissions.status
  const owner = status === 'creator'
  const admin = status === 'administrator'
  const hasFullAccess = isOperator || owner
  const role = isOperator
    ? 'operator'
    : owner
      ? 'owner'
      : admin
        ? 'admin'
        : status === 'kicked'
          ? 'banned'
          : (status ?? 'member')
  return {
    role,
    isChatOwner: hasFullAccess,
    canManageChat: hasFullAccess || (admin && permissions.can_manage_chat),
    canChangeInfo: hasFullAccess || (admin && permissions.can_change_info),
    canRestrictMembers:
      hasFullAccess || (admin && permissions.can_restrict_members),
    canDeleteMessages:
      hasFullAccess || (admin && permissions.can_delete_messages),
  }
}

export function canManageChat(chat: ChatResponse, isOperator = false): boolean {
  return getChatPermissions(chat, isOperator).canManageChat
}

export function canChangeInfo(chat: ChatResponse, isOperator = false): boolean {
  return getChatPermissions(chat, isOperator).canChangeInfo
}

export function canRestrictMembers(
  chat: ChatResponse,
  isOperator = false,
): boolean {
  return getChatPermissions(chat, isOperator).canRestrictMembers
}

export function isChatOwner(chat: ChatResponse, isOperator = false): boolean {
  return getChatPermissions(chat, isOperator).isChatOwner
}
