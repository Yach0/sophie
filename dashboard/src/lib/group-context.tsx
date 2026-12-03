import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useAuth } from './auth-context'
import { getStrictContext } from './get-strict-context'
import {
  getStoredSelectedGroupId,
  groupsQueryOptions,
  persistSelectedGroupId,
  resolveSelectedGroupId,
} from './groups'
import { canManageGroup } from './permissions'
import type { Group } from './groups'

interface GroupContextType {
  groups: Array<Group>
  selectedGroupId: string | null
  selectedGroup: Group | undefined
  setSelectedGroupId: (id: string | null) => void
  isLoading: boolean
  isResolvingSelectedGroup: boolean
  canManage: boolean
}

const [GroupContextProvider, useGroup] =
  getStrictContext<GroupContextType>('GroupProvider')

export function GroupProvider({ children }: { children: React.ReactNode }) {
  const [selectedGroupId, setSelectedGroupIdState] = useState<string | null>(
    () => getStoredSelectedGroupId(),
  )
  const { isAuthenticated } = useAuth()

  const { data: groups = [], isLoading } = useQuery({
    ...groupsQueryOptions,
    enabled: isAuthenticated,
  })

  const effectiveSelectedGroupId = resolveSelectedGroupId(
    selectedGroupId,
    groups,
    isLoading,
  )

  useEffect(() => {
    if (!isLoading && selectedGroupId && !effectiveSelectedGroupId) {
      persistSelectedGroupId(null)
    }
  }, [effectiveSelectedGroupId, isLoading, selectedGroupId])

  const setSelectedGroupId = (id: string | null) => {
    setSelectedGroupIdState(id)
    persistSelectedGroupId(id)
  }

  const selectedGroup = groups.find(
    (group) => group.chat_iid === effectiveSelectedGroupId,
  )

  const canManage = canManageGroup(selectedGroup)
  const isResolvingSelectedGroup = isLoading && !!selectedGroupId

  return (
    <GroupContextProvider
      value={{
        groups,
        selectedGroupId: effectiveSelectedGroupId,
        selectedGroup,
        setSelectedGroupId,
        isLoading,
        isResolvingSelectedGroup,
        canManage,
      }}
    >
      {children}
    </GroupContextProvider>
  )
}

export { useGroup }
