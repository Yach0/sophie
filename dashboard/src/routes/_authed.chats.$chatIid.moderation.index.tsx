import { createFileRoute } from '@tanstack/react-router'
import { t } from 'ttag'
import { panelClass } from '@/features/moderation/shared'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_authed/chats/$chatIid/moderation/')({
  component: ModerationIndex,
})

function ModerationIndex() {
  useLocale()
  return (
    <section className={panelClass}>
      <h2 className="text-lg font-semibold">{t`Moderation`}</h2>
      <p className="text-sm text-muted-foreground">{t`Select a module to view its settings.`}</p>
    </section>
  )
}
