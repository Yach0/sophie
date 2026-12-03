import { IconInfoCircle } from '@tabler/icons-react'
import type { ReactNode } from 'react'

export function ModerationModuleHeader({
  title,
  description,
}: {
  title: string
  description: string
}) {
  return (
    <div>
      <h1 className="text-2xl font-bold text-foreground">{title}</h1>
      <p className="mt-1 text-muted-foreground">{description}</p>
    </div>
  )
}

export function ModerationCard({ children }: { children: ReactNode }) {
  return <div className="rounded-xl border bg-card p-6">{children}</div>
}

export function ModerationInfoCard({
  title,
  children,
}: {
  title: string
  children: ReactNode
}) {
  return (
    <div className="rounded-xl border border-primary/20 bg-primary/5 p-4">
      <div className="flex items-start gap-3">
        <IconInfoCircle className="mt-0.5 size-5 text-primary" />
        <div>
          <h3 className="font-medium text-foreground">{title}</h3>
          <div className="mt-1 text-sm text-muted-foreground">{children}</div>
        </div>
      </div>
    </div>
  )
}
