import { ModerationListContainer } from './moderation-list-container'

export { moderationModules } from './modules'

interface ModerationListProps {
  selectedChatId: string | null
  activeModuleId?: string
  isSidebar?: boolean
}

export function ModerationList(props: ModerationListProps) {
  return <ModerationListContainer {...props} />
}
