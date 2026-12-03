import { Outlet, createFileRoute } from '@tanstack/react-router'
import { useGroup } from '@/lib/group-context'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { ModerationList } from '@/components/moderation/moderation-list'
import { ModuleChips } from '@/components/dashboard/module-chips'
import { RoutePlaceholderState } from '@/components/dashboard/route-state'
import { SplitViewShell } from '@/components/dashboard/split-view-shell'
import { useActiveModerationModuleId } from '@/hooks/use-route-note'

export const Route = createFileRoute('/moderation')({
  component: ModerationLayout,
})

function ModerationLayout() {
  const { selectedGroupId: selectedChatId, isResolvingSelectedGroup } =
    useGroup()
  const moduleId = useActiveModerationModuleId()

  if (isResolvingSelectedGroup) {
    return (
      <DashboardShell header={<ModuleChips />}>
        <RoutePlaceholderState title="Loading selected group..." />
      </DashboardShell>
    )
  }

  if (!selectedChatId) {
    return (
      <DashboardShell header={<ModuleChips />}>
        <RoutePlaceholderState title="Select a group to manage moderation settings" />
      </DashboardShell>
    )
  }

  return (
    <SplitViewShell
      header={<ModuleChips />}
      sidebar={
        <ModerationList
          selectedChatId={selectedChatId}
          activeModuleId={moduleId ?? undefined}
          isSidebar
        />
      }
    >
      <Outlet />
    </SplitViewShell>
  )
}
