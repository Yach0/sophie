import { api } from './api'
import { STORAGE_KEYS, storage } from './storage'
import type { components } from './api-schema'

export type Group = components['schemas']['GroupResponse']

export const groupsQueryKey = ['groups'] as const

export const groupsQueryOptions = {
  queryKey: groupsQueryKey,
  queryFn: async (): Promise<Array<Group>> => {
    const { data } = await api.GET('/groups')
    return data || []
  },
}

export function getStoredSelectedGroupId() {
  return storage.get(STORAGE_KEYS.SELECTED_GROUP)
}

export function persistSelectedGroupId(id: string | null) {
  if (id !== null) {
    storage.set(STORAGE_KEYS.SELECTED_GROUP, id)
    return
  }

  storage.remove(STORAGE_KEYS.SELECTED_GROUP)
}

export function resolveSelectedGroupId(
  selectedGroupId: string | null,
  groups: Array<Group>,
  isLoading: boolean,
) {
  // While loading, don't expose an unvalidated group ID
  if (isLoading) {
    return null
  }

  if (!selectedGroupId) {
    return null
  }

  return groups.some((group) => group.chat_iid === selectedGroupId)
    ? selectedGroupId
    : null
}
