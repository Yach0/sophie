import { createFileRoute } from '@tanstack/react-router'
import { IconAffiliate } from '@tabler/icons-react'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { ModuleChips } from '@/components/dashboard/module-chips'

export const Route = createFileRoute('/federations')({
  component: FederationsPage,
})

function FederationsPage() {
  return (
    <DashboardShell header={<ModuleChips />}>
      <div className="flex min-h-100 flex-col items-center justify-center gap-4 rounded-3xl border border-dashed p-8 text-center">
        <div className="flex size-14 items-center justify-center rounded-2xl bg-rose-500/10 text-rose-500">
          <IconAffiliate size={32} stroke={1.5} />
        </div>
        <div className="space-y-2">
          <h1 className="text-2xl font-semibold">
            Federations are coming soon
          </h1>
          <p className="max-w-md text-sm text-muted-foreground">
            This section will manage federations and cross-group moderation.
          </p>
        </div>
      </div>
    </DashboardShell>
  )
}
