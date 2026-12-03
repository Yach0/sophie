import { useBlocker } from '@tanstack/react-router'
import type { ComponentProps } from 'react'
import { toast } from 'sonner'
import { t } from 'ttag'
import { Button } from '@/components/ui/button'
import { Loading } from '@/components/ui/loading'
import { cn } from '@/lib/utils'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
import { permissionLabel } from './modules'
import type { ModerationPermission } from './modules'

export interface ModuleProps {
  chatIid: string
  canEdit: boolean
}

export const panelClass =
  'grid min-w-0 gap-4 rounded-xl border bg-card p-4 sm:p-5'

export function ReadOnlyBanner({
  permission,
  restrictedRead = false,
}: {
  permission: ModerationPermission
  restrictedRead?: boolean
}) {
  useLocale()
  const label = permissionLabel(permission)

  return (
    <p role="status" className="rounded-lg border bg-muted p-3 text-sm">
      {restrictedRead
        ? t`Read-only access. You need the ${label} permission to view these settings.`
        : t`Read-only access. You need the ${label} permission to make changes.`}
    </p>
  )
}

export function ModuleLoading() {
  useLocale()
  return (
    <div role="status">
      <Loading text={t`Loading…`} />
    </div>
  )
}

export function LoadError({
  error,
  retry,
}: {
  error: unknown
  retry: () => void
}) {
  useLocale()
  return (
    <div role="alert" className={panelClass}>
      <p>{getApiErrorMessage(error, t`Could not load this section.`)}</p>
      <Button
        className="w-fit"
        variant="outline"
        type="button"
        onClick={retry}
      >{t`Retry`}</Button>
    </div>
  )
}

export function mutationError(error: unknown, fallback: string): void {
  toast.error(getApiErrorMessage(error, fallback))
}

export function DirtyGuard({ dirty }: { dirty: boolean }) {
  useLocale()
  const blocker = useBlocker({
    shouldBlockFn: () => dirty,
    enableBeforeUnload: dirty,
    withResolver: true,
  })

  if (blocker.status !== 'blocked') return null

  return (
    <ConfirmDialog
      open
      onOpenChange={(open) => {
        if (!open) blocker.reset()
      }}
      title={t`Discard unsaved changes?`}
      description={t`Leave this page and discard your changes.`}
      confirmLabel={t`Discard changes`}
      onConfirm={blocker.proceed}
      destructive
    />
  )
}

export function NativeSelect({
  className,
  ...props
}: ComponentProps<'select'>) {
  return (
    <select
      {...props}
      className={cn(
        'h-9 w-full min-w-0 rounded-md border border-input bg-background px-2.5 text-sm focus-visible:outline-ring disabled:opacity-50',
        className,
      )}
    />
  )
}

export function FormError({ errors }: { errors: ReadonlyArray<unknown> }) {
  const message = errors.find((error) => typeof error === 'string')
  return typeof message === 'string' ? (
    <p role="alert" className="text-sm text-destructive">
      {message}
    </p>
  ) : null
}

export function chatParams(chatIid: string) {
  return { params: { path: { chat_iid: chatIid } } }
}
