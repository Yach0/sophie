import { RefreshCw } from 'lucide-react'
import { toast } from 'sonner'
import { t } from 'ttag'
import { Button } from '@/components/ui/button'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { useSyncChatsMutation } from './api'

export function SyncChatsButton({ chatIid }: { chatIid?: string }) {
  useLocale()
  const sync = useSyncChatsMutation()
  return (
    <Button
      variant="outline"
      disabled={sync.isPending}
      onClick={() =>
        sync.mutate(chatIid, {
          onError: (error) => toast.error(getApiErrorMessage(error)),
          onSuccess: () =>
            toast.success(chatIid ? t`Permissions updated` : t`Chats updated`),
        })
      }
    >
      <RefreshCw className={sync.isPending ? 'animate-spin' : undefined} />
      {sync.isPending
        ? t`Syncing…`
        : chatIid
          ? t`Sync permissions`
          : t`Sync chats`}
    </Button>
  )
}
