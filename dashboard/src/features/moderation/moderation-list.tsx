import { Link } from '@tanstack/react-router'
import { t } from 'ttag'
import { Badge } from '@/components/ui/badge'
import type { ChatPermissions } from '@/features/chats/permissions'
import { useLocale } from '@/shared/i18n'
import { moderationModules, permissionLabel } from './modules'

export function ModerationList({
  chatIid,
  permissions,
}: {
  chatIid: string
  permissions: ChatPermissions
}) {
  useLocale()

  return (
    <nav aria-label={t`Moderation modules`} className="grid gap-2">
      {moderationModules().map(
        ({ id, icon: Icon, title, description, permission }) => (
          <Link
            key={id}
            to="/chats/$chatIid/moderation/$moduleId"
            params={{ chatIid, moduleId: id }}
            className="grid grid-cols-[auto_1fr] items-start gap-3 rounded-xl border bg-card p-3 hover:bg-accent"
            activeOptions={{ exact: true }}
            activeProps={{ className: 'border-primary bg-accent' }}
          >
            <Icon aria-hidden className="mt-0.5 size-5 text-primary" />
            <div className="grid min-w-0 justify-items-start gap-1">
              <span className="font-medium">{title}</span>
              <span className="text-sm text-muted-foreground">
                {description}
              </span>
              <Badge
                variant={permissions[permission] ? 'secondary' : 'outline'}
              >
                {permissionLabel(permission)}
              </Badge>
            </div>
          </Link>
        ),
      )}
    </nav>
  )
}
