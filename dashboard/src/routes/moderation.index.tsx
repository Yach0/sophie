import { createFileRoute } from '@tanstack/react-router'
import { useGroup } from '@/lib/group-context'
import { RoutePlaceholderState } from '@/components/dashboard/route-state'
import { ModerationList } from '@/components/moderation/moderation-list'

export const Route = createFileRoute('/moderation/')({
  component: ModerationIndex,
})

function ModerationIndex() {
  const { selectedGroupId: selectedChatId } = useGroup()

  return (
    <>
      <div className="lg:hidden">
        <ModerationList selectedChatId={selectedChatId} />
      </div>
      <RoutePlaceholderState title="Select a moderation module from the list to configure" />
    </>
  )
}
