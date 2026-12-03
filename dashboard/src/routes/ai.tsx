import { createFileRoute } from '@tanstack/react-router'
import { IconSparkles } from '@tabler/icons-react'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { ModuleChips } from '@/components/dashboard/module-chips'

export const Route = createFileRoute('/ai')({
  component: AiPage,
})

function AiPage() {
  return (
    <DashboardShell header={<ModuleChips />}>
      <div className="flex min-h-100 flex-col items-center justify-center gap-4 rounded-3xl border border-dashed p-8 text-center">
        <div className="flex size-14 items-center justify-center rounded-2xl bg-cyan-500/10 text-cyan-500">
          <IconSparkles size={32} stroke={1.5} />
        </div>
        <div className="space-y-2">
          <h1 className="text-2xl font-semibold">AI tools are coming soon</h1>
          <p className="max-w-md text-sm text-muted-foreground">
            This section is reserved for AI-powered group management features.
          </p>
        </div>
      </div>
    </DashboardShell>
  )
}
