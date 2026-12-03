import { AiAutoModerator } from './ai-auto-moderator'
import { Antiflood } from './antiflood'
import { Reports } from './reports'
import { RulesModule } from './rules-module'
import type { ReactNode } from 'react'

export interface ModerationModuleDefinition {
  id: string
  name: string
  description: string
  icon: string
  render: () => ReactNode
}

export const moderationModules: Array<ModerationModuleDefinition> = [
  {
    id: 'rules',
    name: 'Rules',
    description: 'Configure the rules message for your group',
    icon: '📜',
    render: () => <RulesModule />,
  },
  {
    id: 'ai-auto-moderator',
    name: 'AI Auto Moderator',
    description: 'Automatically detect and moderate inappropriate content',
    icon: '🤖',
    render: () => <AiAutoModerator />,
  },
  {
    id: 'antiflood',
    name: 'Antiflood',
    description: 'Prevent spam and message flooding',
    icon: '🌊',
    render: () => <Antiflood />,
  },
  {
    id: 'reports',
    name: 'Reports',
    description: 'Handle user reports and moderation actions',
    icon: '🚩',
    render: () => <Reports />,
  },
]

export function getModerationModule(moduleId: string | undefined) {
  return moderationModules.find((module) => module.id === moduleId)
}
