import type { ReactNode } from 'react'

interface RouteMessageProps {
  title: string
  description?: string
}

export function RouteEmptyState({ title, description }: RouteMessageProps) {
  return (
    <div className="flex h-[50vh] flex-col items-center justify-center text-center">
      <h1 className="text-2xl font-bold">{title}</h1>
      {description ? (
        <p className="text-muted-foreground">{description}</p>
      ) : null}
    </div>
  )
}

export function RoutePlaceholderState({
  title,
  description,
}: RouteMessageProps) {
  return (
    <div className="hidden h-64 items-center justify-center rounded-3xl border-2 border-dashed text-muted-foreground lg:flex">
      <div className="max-w-sm text-center">
        <p className="font-medium">{title}</p>
        {description ? <p className="text-sm">{description}</p> : null}
      </div>
    </div>
  )
}

export function RouteLoadingState({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-[16rem] items-center justify-center">
      {children}
    </div>
  )
}
