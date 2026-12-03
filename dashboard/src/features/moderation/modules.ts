import {
  IconAlertTriangle,
  IconArrowBarToDown,
  IconFilter,
  IconLock,
  IconShield,
  IconListDetails,
} from '@tabler/icons-react'
import { t } from 'ttag'

export function moderationModules() {
  return [
    {
      id: 'rules',
      icon: IconListDetails,
      title: t`Rules`,
      description: t`Set the rules members can view in Telegram.`,
      permission: 'canChangeInfo',
    },
    {
      id: 'antiflood',
      icon: IconArrowBarToDown,
      title: t`Antiflood`,
      description: t`Limit repeated messages and choose an action.`,
      permission: 'canRestrictMembers',
    },
    {
      id: 'ai-moderator',
      icon: IconShield,
      title: t`AI Auto-Moderator`,
      description: t`Set detection levels for each content category.`,
      permission: 'canRestrictMembers',
    },
    {
      id: 'locks',
      icon: IconLock,
      title: t`Locks`,
      description: t`Block selected kinds of messages.`,
      permission: 'canChangeInfo',
    },
    {
      id: 'filters',
      icon: IconFilter,
      title: t`Filters`,
      description: t`Run actions when a message matches a trigger.`,
      permission: 'canChangeInfo',
    },
    {
      id: 'warns',
      icon: IconAlertTriangle,
      title: t`Warns`,
      description: t`Set warning limits and look up a member’s warnings.`,
      permission: 'canRestrictMembers',
    },
  ] as const
}

export type ModerationModuleId = ReturnType<
  typeof moderationModules
>[number]['id']
export type ModerationPermission = ReturnType<
  typeof moderationModules
>[number]['permission']

export function permissionLabel(permission: ModerationPermission): string {
  return permission === 'canChangeInfo' ? t`Change Info` : t`Restrict Members`
}
