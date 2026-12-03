import { IconArrowLeft } from '@tabler/icons-react'
import { Link, createFileRoute } from '@tanstack/react-router'
import { createElement } from 'react'
import { t } from 'ttag'
import { buttonVariants } from '@/components/ui/button'
import { AiModerator } from '@/features/moderation/ai-moderator/ai-moderator'
import { Antiflood } from '@/features/moderation/antiflood/antiflood'
import { Filters } from '@/features/moderation/filters/filters'
import { Locks } from '@/features/moderation/locks/locks'
import { moderationModules } from '@/features/moderation/modules'
import type { ModerationModuleId } from '@/features/moderation/modules'
import { Rules } from '@/features/moderation/rules/rules'
import { Warns } from '@/features/moderation/warns/warns'
import { useLocale } from '@/shared/i18n'

const pages = {
  rules: Rules,
  antiflood: Antiflood,
  'ai-moderator': AiModerator,
  locks: Locks,
  filters: Filters,
  warns: Warns,
} satisfies Record<ModerationModuleId, typeof Rules>

export const Route = createFileRoute(
  '/_authed/chats/$chatIid/moderation/$moduleId',
)({
  component: ModerationDetail,
})

function ModerationDetail() {
  useLocale()
  const { chat, permissions } = Route.useRouteContext()
  const { chatIid, moduleId } = Route.useParams()
  if (!chat) return null

  const module = moderationModules().find(({ id }) => id === moduleId)

  return (
    <section className="grid gap-4">
      <Link
        to="/chats/$chatIid/moderation"
        params={{ chatIid }}
        className={buttonVariants({
          variant: 'outline',
          size: 'sm',
          className: module ? 'w-fit lg:hidden' : 'w-fit',
        })}
      >
        <IconArrowLeft aria-hidden />
        {t`Back to moderation`}
      </Link>
      <header className="grid gap-1">
        <h2 className="text-xl font-semibold">
          {module?.title ?? t`Module not found`}
        </h2>
        <p className="text-sm text-muted-foreground">
          {module?.description ?? t`Select a moderation module from the list.`}
        </p>
      </header>
      {module &&
        createElement(pages[module.id], {
          key: chatIid,
          chatIid,
          canEdit: permissions[module.permission],
        })}
    </section>
  )
}
