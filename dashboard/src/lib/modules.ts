import {
  IconAffiliate,
  IconBan,
  IconFileText,
  IconNote,
  IconShieldCheck,
  IconSparkles,
} from '@tabler/icons-react'
import type { Icon } from '@tabler/icons-react'

export type ModulePath =
  | '/notes'
  | '/moderation'
  | '/disabling'
  | '/ai'
  | '/federations'
  | '/logging'

export interface Module {
  to: ModulePath
  label: string
  description: string
  icon: Icon
  color: string
}

export const modules: ReadonlyArray<Module> = [
  {
    to: '/notes',
    label: 'Notes',
    description: 'Manage your group notes and snippets',
    icon: IconNote,
    color: 'text-blue-500',
  },
  {
    to: '/moderation',
    label: 'Moderation',
    description: 'Configure auto-moderation and content filtering',
    icon: IconShieldCheck,
    color: 'text-purple-500',
  },
  {
    to: '/disabling',
    label: 'Commands',
    description: 'Enable or disable bot commands',
    icon: IconBan,
    color: 'text-orange-500',
  },
  {
    to: '/ai',
    label: 'AI',
    description: 'AI-powered group management and assistance',
    icon: IconSparkles,
    color: 'text-cyan-500',
  },
  {
    to: '/federations',
    label: 'Federations',
    description: 'Manage group federations and cross-group bans',
    icon: IconAffiliate,
    color: 'text-rose-500',
  },
  {
    to: '/logging',
    label: 'Logging',
    description: 'View and configure group activity logs',
    icon: IconFileText,
    color: 'text-zinc-500',
  },
] as const
