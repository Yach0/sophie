import type { Group } from './groups'

export type PermissionLevel =
  | 'owner'
  | 'admin'
  | 'member'
  | 'restricted'
  | 'left'
  | 'banned'

const STATUS_TO_LEVEL: Record<string, PermissionLevel> = {
  creator: 'owner',
  administrator: 'admin',
  member: 'member',
  restricted: 'restricted',
  left: 'left',
  kicked: 'banned',
}

/**
 * Maps the permissions.status field from the API to a PermissionLevel.
 */
export function getPermissionLevel(group: Group | undefined): PermissionLevel {
  if (!group?.permissions) return 'member'
  const { status } = group.permissions
  return status ? (STATUS_TO_LEVEL[status] ?? 'member') : 'member'
}

/**
 * Returns true if the user is an owner or administrator of the group.
 */
export function canManageGroup(group: Group | undefined): boolean {
  const level = getPermissionLevel(group)
  return level === 'owner' || level === 'admin'
}

/**
 * Returns true if the user is an owner, or an admin with `can_change_info` permission.
 */
export function canEditSettings(group: Group | undefined): boolean {
  if (!group?.permissions) return false

  const { status } = group.permissions
  if (status === 'creator') return true
  if (status === 'administrator') {
    return group.permissions.can_change_info === true
  }
  return false
}

/**
 * Returns true if the user is an owner, or an admin with `can_delete_messages` permission.
 */
export function canManageMessages(group: Group | undefined): boolean {
  if (!group?.permissions) return false

  const { status } = group.permissions
  if (status === 'creator') return true
  if (status === 'administrator') {
    return group.permissions.can_delete_messages === true
  }
  return false
}
