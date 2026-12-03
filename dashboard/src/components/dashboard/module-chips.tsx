import { useNavigate, useRouterState } from '@tanstack/react-router'
import {
  getActiveModule,
  getModuleNavigationTarget,
} from './module-chips-utils'
import { cn } from '@/lib/utils'
import { modules } from '@/lib/modules'
import {
  Toggle,
  ToggleGroup,
} from '@/components/animate-ui/components/base/toggle-group'

export function ModuleChips() {
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const navigate = useNavigate()

  const activeModule = getActiveModule(pathname)

  return (
    <ToggleGroup
      value={activeModule ? [activeModule.to] : []}
      onValueChange={(val: Array<string>) => {
        const target = getModuleNavigationTarget(val)
        if (target) {
          void navigate({ to: target })
        }
      }}
      className="p-1 rounded-xl border border-border bg-secondary/30"
    >
      {modules.map((module) => {
        const isActive = activeModule?.to === module.to
        return (
          <Toggle
            key={module.to}
            value={module.to}
            className={cn(
              'gap-2 px-3 py-1.5 transition-colors aria-pressed:text-primary active:text-primary',
            )}
          >
            <module.icon
              size={18}
              stroke={2}
              className={cn(
                'shrink-0 transition-colors',
                isActive ? 'text-primary' : module.color,
              )}
            />
            <span>{module.label}</span>
          </Toggle>
        )
      })}
    </ToggleGroup>
  )
}
