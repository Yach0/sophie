import { IconArrowLeft } from '@tabler/icons-react'
import { Link } from '@tanstack/react-router'
import { t } from 'ttag'
import { buttonVariants } from '@/components/ui/button'
import { useLocale } from '@/shared/i18n'

export function NotesBackLink({ chatIid }: { chatIid: string }) {
  useLocale()
  return (
    <Link
      to="/chats/$chatIid/notes"
      params={{ chatIid }}
      className={buttonVariants({
        variant: 'outline',
        size: 'sm',
        className: 'w-fit',
      })}
    >
      <IconArrowLeft aria-hidden="true" />
      {t`Back to notes`}
    </Link>
  )
}
