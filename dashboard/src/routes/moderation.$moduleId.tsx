import { createFileRoute, useParams } from '@tanstack/react-router'
import { getModerationModule } from '@/components/moderation/modules'

export const Route = createFileRoute('/moderation/$moduleId')({
  component: ModerationModule,
})

function ModerationModule() {
  const { moduleId } = useParams({ from: '/moderation/$moduleId' })
  const module = getModerationModule(moduleId)

  return module ? (
    module.render()
  ) : (
    <div className="flex h-64 items-center justify-center text-muted-foreground">
      Module not found
    </div>
  )
}
