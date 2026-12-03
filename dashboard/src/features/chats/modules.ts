import { t } from 'ttag'

export function chatModules() {
  return [
    { section: '', to: '/chats/$chatIid', label: t`Overview` },
    { section: 'notes', to: '/chats/$chatIid/notes', label: t`Notes` },
    {
      section: 'moderation',
      to: '/chats/$chatIid/moderation',
      label: t`Moderation`,
    },
    {
      section: 'disabling',
      to: '/chats/$chatIid/disabling',
      label: t`Disabling`,
    },
    { section: 'logging', to: '/chats/$chatIid/logging', label: t`Logging` },
  ] as const
}
