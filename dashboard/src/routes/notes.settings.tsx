import { createFileRoute } from '@tanstack/react-router'
import { RouteEmptyState } from '@/components/dashboard/route-state'
import { useGroup } from '@/lib/group-context'
import { NotesSettingsContent } from '@/components/notes/notes-settings-dialog'

export const Route = createFileRoute('/notes/settings')({
  component: NotesSettingsPage,
})

function NotesSettingsPage() {
  const { selectedGroupId } = useGroup()

  if (!selectedGroupId) {
    return (
      <RouteEmptyState
        title="No group selected"
        description="Please select a group first"
      />
    )
  }

  return (
    <div className="flex flex-col gap-6 mx-auto w-full max-w-2xl">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-bold">Notes Settings</h1>
        <p className="text-muted-foreground">
          Configure how users access notes in this group.
        </p>
      </div>
      <div className="rounded-lg border p-6">
        <NotesSettingsContent chatIid={selectedGroupId} />
      </div>
    </div>
  )
}
