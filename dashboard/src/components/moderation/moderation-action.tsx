import { useState } from 'react'
import { ModerationCard } from './shared'
import { Switch } from '@/components/animate-ui/components/base/switch'

export type ModerationActionType =
  'mute' | 'kick' | 'ban' | 'delete' | 'warn' | 'log'

export interface ModerationActionOption {
  id: ModerationActionType
  name: string
  description: string
  enabled: boolean
}

const defaultActions: Array<ModerationActionOption> = [
  {
    id: 'delete',
    name: 'Delete Message',
    description: 'Remove the offending message',
    enabled: true,
  },
  {
    id: 'warn',
    name: 'Warn User',
    description: 'Send a warning to the user',
    enabled: true,
  },
  {
    id: 'mute',
    name: 'Mute User',
    description: 'Temporarily mute the user',
    enabled: false,
  },
  {
    id: 'kick',
    name: 'Kick User',
    description: 'Remove the user from the group',
    enabled: false,
  },
  {
    id: 'ban',
    name: 'Ban User',
    description: 'Permanently ban the user',
    enabled: false,
  },
  {
    id: 'log',
    name: 'Log Only',
    description: 'Just log the incident without taking action',
    enabled: false,
  },
]

interface ModerationActionProps {
  title?: string
  description?: string
  actions?: Array<ModerationActionOption>
  onActionsChange?: (actions: Array<ModerationActionOption>) => void
  disabled?: boolean
  noCard?: boolean
}

export function ModerationActionComponent({
  title = 'Moderation Action',
  actions: controlledActions,
  onActionsChange,
  disabled = false,
  noCard = false,
}: ModerationActionProps) {
  const [localActions, setLocalActions] = useState<
    Array<ModerationActionOption>
  >(controlledActions || defaultActions)

  const actions = controlledActions || localActions
  const setActions = onActionsChange || setLocalActions

  const handleActionToggle = (actionId: ModerationActionType) => {
    if (disabled) return
    setActions(
      actions.map((action) =>
        action.id === actionId
          ? { ...action, enabled: !action.enabled }
          : action,
      ),
    )
  }

  const enabledActions = actions.filter((action) => action.enabled)

  const content = (
    <div
      className={
        disabled ? 'pointer-events-none opacity-50 grayscale-[0.5]' : ''
      }
    >
      <div className="mb-4">
        <h3 className="font-medium text-foreground">{title}</h3>
      </div>

      <div className="space-y-3">
        {actions.map((action) => (
          <div
            key={action.id}
            className="flex items-center justify-between border-b py-3 last:border-b-0"
          >
            <div>
              <h4 className="font-medium text-foreground">{action.name}</h4>
              <p className="text-sm text-muted-foreground">
                {action.description}
              </p>
            </div>
            <Switch
              checked={action.enabled}
              onCheckedChange={() => handleActionToggle(action.id)}
              disabled={disabled}
            />
          </div>
        ))}
      </div>

      {enabledActions.length === 0 ? (
        <div className="mt-4 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3">
          <p className="text-sm text-amber-800 dark:text-amber-200">
            No actions selected. Please select at least one action to take when
            this rule is triggered.
          </p>
        </div>
      ) : null}
    </div>
  )

  if (noCard) {
    return <div className="py-6">{content}</div>
  }

  return <ModerationCard>{content}</ModerationCard>
}
