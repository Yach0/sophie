import { useLocale } from '@/shared/i18n'
import { ReadOnlyBanner } from '../shared'
import type { ModuleProps } from '../shared'
import { WarnSettings } from './warn-settings'
import { UserWarns } from './user-warns'

export function Warns({ chatIid, canEdit }: ModuleProps) {
  useLocale()
  if (!canEdit)
    return <ReadOnlyBanner permission="canRestrictMembers" restrictedRead />
  return (
    <div className="grid gap-4">
      <WarnSettings chatIid={chatIid} />
      <UserWarns chatIid={chatIid} />
    </div>
  )
}
