import { useMemo } from 'react'
import { useGroup } from '@/lib/group-context'
import {
  canEditSettings,
  canManageGroup,
  canManageMessages,
  getPermissionLevel,
} from '@/lib/permissions'

/**
 * Hook that computes permission-related values from the currently selected group.
 */
export function usePermissions() {
  const { selectedGroup } = useGroup()

  return useMemo(
    () => ({
      permissionLevel: getPermissionLevel(selectedGroup),
      canManage: canManageGroup(selectedGroup),
      canEditSettings: canEditSettings(selectedGroup),
      canManageMessages: canManageMessages(selectedGroup),
    }),
    [selectedGroup],
  )
}
