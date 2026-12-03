import { Dialog } from '@base-ui/react/dialog'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { t } from 'ttag'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from './confirm-dialog'

export function EditorDialog({
  title,
  children,
  onClose,
  pending = false,
  dirty,
  className,
}: {
  title: string
  children: ReactNode
  onClose: () => void
  pending?: boolean
  dirty?: boolean
  className?: string
}) {
  useLocale()
  const [confirmDiscard, setConfirmDiscard] = useState(false)

  return (
    <Dialog.Root
      open
      onOpenChange={(open, details) => {
        if (open) return
        if (pending || confirmDiscard) {
          details.cancel()
        } else if (dirty) {
          details.cancel()
          setConfirmDiscard(true)
        } else {
          onClose()
        }
      }}
    >
      <Dialog.Portal>
        <Dialog.Backdrop
          data-slot="editor-dialog-backdrop"
          className="fixed inset-0 z-50 bg-black/40"
        />
        <Dialog.Popup
          className={cn(
            'fixed top-1/2 left-1/2 z-50 grid max-h-[90dvh] w-[calc(100%-2rem)] max-w-3xl -translate-x-1/2 -translate-y-1/2 gap-4 overflow-auto rounded-xl border bg-background p-5 shadow-lg outline-none',
            className,
          )}
        >
          <div className="flex items-center justify-between gap-3">
            <Dialog.Title className="text-lg font-semibold">
              {title}
            </Dialog.Title>
            <Dialog.Close
              disabled={pending}
              render={<Button type="button" variant="ghost" size="sm" />}
            >
              {dirty === undefined ? t`Close` : t`Cancel`}
            </Dialog.Close>
          </div>
          {children}
          <ConfirmDialog
            open={confirmDiscard}
            onOpenChange={setConfirmDiscard}
            title={t`Discard unsaved changes?`}
            description={t`Your changes will be lost if you close this dialog.`}
            confirmLabel={t`Discard changes`}
            onConfirm={onClose}
            destructive
          />
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
