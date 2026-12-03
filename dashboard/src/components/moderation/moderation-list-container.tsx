import { useNavigate } from '@tanstack/react-router'
import { moderationModules } from './moderation-list'
import type { ModerationModuleDefinition as ModerationModule } from './modules'
import type { ItemListItemProps } from '@/components/ui/items-list'
import { ItemsList } from '@/components/ui/items-list'

interface ModerationListContainerProps {
  selectedChatId: string | null
  activeModuleId?: string
  isSidebar?: boolean
}

export function ModerationListContainer({
  activeModuleId,
  isSidebar,
}: ModerationListContainerProps) {
  const navigate = useNavigate()

  const handleModuleClick = (module: ModerationModule) => {
    navigate({
      to: '/moderation/$moduleId',
      params: { moduleId: module.id },
    })
  }

  const renderModuleItem = (props: ItemListItemProps<ModerationModule>) => {
    const { item: module } = props

    return (
      <div className="flex items-center gap-3">
        <span className="text-2xl">{module.icon}</span>
        <div className={isSidebar ? 'hidden lg:block' : ''}>
          <h3 className="font-medium text-foreground">{module.name}</h3>
          {!isSidebar && (
            <p className="mt-1 text-sm text-muted-foreground">
              {module.description}
            </p>
          )}
        </div>
      </div>
    )
  }

  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      <ModerationListHeader isSidebar={isSidebar} />

      <ModerationListContent
        activeModuleId={activeModuleId}
        isSidebar={isSidebar}
        onModuleClick={handleModuleClick}
        renderItem={renderModuleItem}
      />
    </div>
  )
}

interface ModerationListHeaderProps {
  isSidebar?: boolean
}

function ModerationListHeader({ isSidebar }: ModerationListHeaderProps) {
  if (isSidebar) return null

  return <h2 className="text-2xl font-bold mb-4 mt-6">Moderation</h2>
}

interface ModerationListContentProps {
  activeModuleId?: string
  isSidebar?: boolean
  onModuleClick: (module: ModerationModule) => void
  renderItem: (props: ItemListItemProps<ModerationModule>) => React.ReactNode
}

function ModerationListContent({
  activeModuleId,
  onModuleClick,
  renderItem,
}: ModerationListContentProps) {
  return (
    <div className="flex-1 overflow-y-auto pb-4">
      <ItemsList<ModerationModule>
        items={moderationModules}
        activeItemId={activeModuleId}
        getItemId={(module) => module.id}
        onItemClick={onModuleClick}
        renderItem={renderItem}
      />
    </div>
  )
}
