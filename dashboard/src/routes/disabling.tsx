import { createFileRoute } from '@tanstack/react-router'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import {
  RouteEmptyState,
  RouteLoadingState,
} from '@/components/dashboard/route-state'
import { Loading } from '@/components/ui/loading'
import { DisablingManager } from '@/components/disabling/disabling-manager'
import { ModuleChips } from '@/components/dashboard/module-chips'
import { disableableCommandsQueryOptions } from '@/lib/disabling'
import {
  useDisableableCommands,
  useDisabledCommands,
} from '@/lib/disabling-data'

export const Route = createFileRoute('/disabling')({
  component: DisablingPage,
  loader: ({ context: { queryClient } }) => {
    void queryClient.ensureQueryData(disableableCommandsQueryOptions())
  },
})

function DisablingPage() {
  const {
    data: disabledData,
    isLoading: isDisabledLoading,
    selectedGroupId,
    isResolvingSelectedGroup,
  } = useDisabledCommands()
  const { data: disableableData, isLoading: isDisableableLoading } =
    useDisableableCommands()

  if (isDisabledLoading || isDisableableLoading || isResolvingSelectedGroup)
    return (
      <DashboardShell>
        <RouteLoadingState>
          <Loading />
        </RouteLoadingState>
      </DashboardShell>
    )

  if (!selectedGroupId) {
    return (
      <DashboardShell>
        <RouteEmptyState
          title="No group selected"
          description="Please select a group first"
        />
      </DashboardShell>
    )
  }

  return (
    <DashboardShell header={<ModuleChips />}>
      <div className="flex flex-col gap-6 mx-auto w-full">
        <div className="flex flex-col gap-2">
          <h1 className="text-3xl font-bold">Command Management</h1>
          <p className="text-muted-foreground">
            Enable or disable commands for your group
          </p>
        </div>
        <DisablingManager
          disabled={disabledData?.disabled || []}
          disableable={disableableData?.disableable || []}
          chatIid={selectedGroupId}
        />
      </div>
    </DashboardShell>
  )
}
