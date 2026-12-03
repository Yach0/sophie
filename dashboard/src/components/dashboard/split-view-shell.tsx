import { DashboardShell } from './dashboard-shell'
import type { ReactNode } from 'react'

interface SplitViewShellProps {
  header?: ReactNode
  sidebar: ReactNode
  children: ReactNode
}

export function SplitViewShell({
  header,
  sidebar,
  children,
}: SplitViewShellProps) {
  return (
    <DashboardShell header={header}>
      <div className="flex h-full gap-6">
        <aside className="hidden w-64 shrink-0 overflow-hidden pr-6 lg:block">
          <div className="flex h-full flex-col">{sidebar}</div>
        </aside>
        <div className="min-w-0 flex-1">{children}</div>
      </div>
    </DashboardShell>
  )
}
